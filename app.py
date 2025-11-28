import streamlit as st
import tarfile
import gzip
import os
import tempfile
import re
from datetime import datetime
from io import BytesIO

# Page configuration
st.set_page_config(
    page_title="Log Analyzer",
    page_icon="📋",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #FF6B35;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .log-entry {
        font-family: 'Courier New', monospace;
        font-size: 0.85rem;
        padding: 0.3rem 0;
        border-bottom: 1px solid #eee;
    }
    .log-error { color: #dc3545; background-color: #fff5f5; }
    .log-warning { color: #ffc107; background-color: #fffbeb; }
    .log-info { color: #17a2b8; background-color: #f0faff; }
    .log-debug { color: #6c757d; background-color: #f8f9fa; }
    .stats-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)


def extract_tar_gz(uploaded_file):
    """Extract .tar.gz file and return list of log contents."""
    logs = {}
    with tempfile.TemporaryDirectory() as tmpdir:
        tar_path = os.path.join(tmpdir, "archive.tar.gz")
        with open(tar_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        
        with tarfile.open(tar_path, "r:gz") as tar:
            for member in tar.getmembers():
                if member.isfile():
                    f = tar.extractfile(member)
                    if f:
                        try:
                            content = f.read().decode('utf-8', errors='ignore')
                            logs[member.name] = content
                        except Exception as e:
                            logs[member.name] = f"Error reading file: {str(e)}"
    return logs


def extract_gz(uploaded_file):
    """Extract .gz file and return content."""
    try:
        content = gzip.decompress(uploaded_file.getvalue()).decode('utf-8', errors='ignore')
        filename = uploaded_file.name.replace('.gz', '')
        return {filename: content}
    except Exception as e:
        return {"error": f"Error extracting file: {str(e)}"}


def read_log_file(uploaded_file):
    """Read plain .log file."""
    try:
        content = uploaded_file.getvalue().decode('utf-8', errors='ignore')
        return {uploaded_file.name: content}
    except Exception as e:
        return {"error": f"Error reading file: {str(e)}"}


def split_log_entries(content, split_pattern=None):
    """Split log content into individual entries."""
    if split_pattern:
        # Custom pattern
        entries = re.split(split_pattern, content)
    else:
        # Default: split by common log patterns (timestamp at start of line)
        # Matches patterns like: 2024-01-01, [2024-01-01], Jan 01, etc.
        patterns = [
            r'(?=\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})',  # ISO format
            r'(?=\[\d{4}-\d{2}-\d{2})',  # [2024-01-01...]
            r'(?=\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})',  # Syslog format
            r'(?=\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2})',  # Apache format
        ]
        
        entries = [content]
        for pattern in patterns:
            if len(entries) == 1:
                new_entries = re.split(pattern, content)
                if len(new_entries) > 1:
                    entries = new_entries
                    break
        
        # If no pattern matched, split by newlines
        if len(entries) == 1:
            entries = content.split('\n')
    
    return [e.strip() for e in entries if e.strip()]


def categorize_log_level(entry):
    """Categorize log entry by level."""
    entry_lower = entry.lower()
    if any(word in entry_lower for word in ['error', 'exception', 'fail', 'fatal', 'critical']):
        return 'ERROR'
    elif any(word in entry_lower for word in ['warn', 'warning']):
        return 'WARNING'
    elif any(word in entry_lower for word in ['debug', 'trace']):
        return 'DEBUG'
    elif any(word in entry_lower for word in ['info']):
        return 'INFO'
    return 'OTHER'


def get_level_color(level):
    """Get CSS class for log level."""
    colors = {
        'ERROR': 'log-error',
        'WARNING': 'log-warning',
        'INFO': 'log-info',
        'DEBUG': 'log-debug',
        'OTHER': ''
    }
    return colors.get(level, '')


# Header
st.markdown('<p class="main-header">📋 Log Analyzer</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Upload and analyze log files (.tar.gz, .gz, .log)</p>', unsafe_allow_html=True)

# Initialize session state
if "logs" not in st.session_state:
    st.session_state.logs = {}
if "entries" not in st.session_state:
    st.session_state.entries = {}

# Sidebar
with st.sidebar:
    st.header("📁 Upload Log File")
    
    uploaded_file = st.file_uploader(
        "Choose a log file",
        type=['tar.gz', 'gz', 'log', 'txt'],
        help="Supported formats: .tar.gz, .gz, .log, .txt"
    )
    
    if uploaded_file:
        st.success(f"✅ Uploaded: {uploaded_file.name}")
        st.caption(f"Size: {uploaded_file.size / 1024:.2f} KB")
        
        # Process file based on extension
        if st.button("🔄 Process File", use_container_width=True):
            with st.spinner("Processing..."):
                filename = uploaded_file.name.lower()
                
                if filename.endswith('.tar.gz') or filename.endswith('.tgz'):
                    st.session_state.logs = extract_tar_gz(uploaded_file)
                elif filename.endswith('.gz'):
                    st.session_state.logs = extract_gz(uploaded_file)
                else:
                    st.session_state.logs = read_log_file(uploaded_file)
                
                # Split entries for each log file
                st.session_state.entries = {}
                for name, content in st.session_state.logs.items():
                    st.session_state.entries[name] = split_log_entries(content)
                
                st.success("✅ Processing complete!")
                st.rerun()
    
    st.divider()
    
    # Filter options
    st.header("🔍 Filters")
    
    log_level_filter = st.multiselect(
        "Log Level",
        ["ERROR", "WARNING", "INFO", "DEBUG", "OTHER"],
        default=["ERROR", "WARNING", "INFO", "DEBUG", "OTHER"]
    )
    
    search_term = st.text_input("🔎 Search", placeholder="Search in logs...")
    
    st.divider()
    
    # Clear data
    if st.button("🗑️ Clear All", use_container_width=True):
        st.session_state.logs = {}
        st.session_state.entries = {}
        st.rerun()

# Main content
if st.session_state.logs:
    # Statistics
    total_entries = sum(len(entries) for entries in st.session_state.entries.values())
    total_files = len(st.session_state.logs)
    
    # Count by level
    level_counts = {"ERROR": 0, "WARNING": 0, "INFO": 0, "DEBUG": 0, "OTHER": 0}
    for entries in st.session_state.entries.values():
        for entry in entries:
            level = categorize_log_level(entry)
            level_counts[level] += 1
    
    # Stats row
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("📄 Files", total_files)
    with col2:
        st.metric("📝 Total Entries", total_entries)
    with col3:
        st.metric("❌ Errors", level_counts["ERROR"])
    with col4:
        st.metric("⚠️ Warnings", level_counts["WARNING"])
    with col5:
        st.metric("ℹ️ Info", level_counts["INFO"])
    
    st.divider()
    
    # File tabs
    if total_files > 0:
        file_names = list(st.session_state.logs.keys())
        tabs = st.tabs(file_names)
        
        for tab, file_name in zip(tabs, file_names):
            with tab:
                entries = st.session_state.entries.get(file_name, [])
                
                # Filter entries
                filtered_entries = []
                for entry in entries:
                    level = categorize_log_level(entry)
                    
                    # Apply level filter
                    if level not in log_level_filter:
                        continue
                    
                    # Apply search filter
                    if search_term and search_term.lower() not in entry.lower():
                        continue
                    
                    filtered_entries.append((entry, level))
                
                st.caption(f"Showing {len(filtered_entries)} of {len(entries)} entries")
                
                # Display entries
                if filtered_entries:
                    # Export button
                    col1, col2 = st.columns([3, 1])
                    with col2:
                        export_data = "\n---\n".join([e[0] for e in filtered_entries])
                        st.download_button(
                            "📥 Export Filtered",
                            export_data,
                            file_name=f"filtered_{file_name}",
                            mime="text/plain"
                        )
                    
                    # Log entries display
                    for i, (entry, level) in enumerate(filtered_entries[:500]):  # Limit display
                        level_emoji = {"ERROR": "❌", "WARNING": "⚠️", "INFO": "ℹ️", "DEBUG": "🔍", "OTHER": "📝"}
                        
                        with st.expander(f"{level_emoji.get(level, '📝')} Entry {i+1} - {level}", expanded=(level == "ERROR")):
                            st.code(entry, language="log")
                    
                    if len(filtered_entries) > 500:
                        st.warning(f"Showing first 500 entries. {len(filtered_entries) - 500} more entries not displayed.")
                else:
                    st.info("No entries match the current filters.")

else:
    # Empty state
    st.info("👆 Upload a log file using the sidebar to get started.")
    
    # Instructions
    with st.expander("📖 Supported Formats & Features"):
        st.markdown("""
        ### Supported File Formats
        - **`.tar.gz` / `.tgz`** - Compressed tar archives containing multiple log files
        - **`.gz`** - Gzip compressed single files
        - **`.log` / `.txt`** - Plain text log files
        
        ### Features
        - 📊 **Automatic log splitting** - Detects common timestamp patterns
        - 🏷️ **Level categorization** - Auto-categorizes ERROR, WARNING, INFO, DEBUG
        - 🔍 **Search & filter** - Find specific entries quickly
        - 📥 **Export** - Download filtered results
        
        ### Supported Log Formats
        - ISO timestamps: `2024-01-01T12:00:00`
        - Syslog format: `Jan 01 12:00:00`
        - Apache format: `01/Jan/2024:12:00:00`
        - Bracketed timestamps: `[2024-01-01 12:00:00]`
        """)

# Footer
st.divider()
st.caption("Log Analyzer • Built with Streamlit")
