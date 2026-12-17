from pathlib import Path
import re

dashboard = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
widget = Path(r"E:\Python project for bot\MEPZDashboard\notification_widget.py")

backup = dashboard.with_suffix(".before_clean_notification_top.py")
backup.write_text(dashboard.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")

widget_code = r'''
from pathlib import Path
import json
import streamlit as st

NOTIFICATION_FILE = Path(r"E:\Python project for bot\NewsExportImport\data\website_notifications.json")


def _load_notifications():
    try:
        if NOTIFICATION_FILE.exists():
            data = json.loads(NOTIFICATION_FILE.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def show_mepz_notification_box():
    notifications = _load_notifications()

    st.markdown("## MEPZ Trade Intelligence Status")

    if not notifications:
        st.info("No update notification is available yet. Run the newsbot once and refresh the website.")
        return

    latest = notifications[0]
    quality = latest.get("quality", {})

    slot = str(latest.get("slot", "Not available"))
    if slot == "Manual / Off-slot Run":
        slot = "Manual Update"

    with st.container(border=True):
        st.success("Latest update completed")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Run Type", slot)

        with col2:
            st.metric("Today Records", latest.get("database_records_today", "Not available"))

        with col3:
            st.metric("Clean PDF News", quality.get("selected_count", "Not available"))

        st.write(f"**Date and Time:** {latest.get('date_time', 'Not available')}")
        st.write(f"**Latest PDF:** {latest.get('latest_pdf', 'Not available')}")
        st.write(f"**Duplicate/Repetitive Stories Removed:** {quality.get('duplicates_removed', 'Not available')}")
        st.write(f"**Incomplete/Title-only Items Skipped:** {quality.get('incomplete_skipped', 'Not available')}")

        st.caption(latest.get("message", ""))

    with st.expander("Previous notifications"):
        for item in notifications[1:10]:
            q = item.get("quality", {})
            st.write(
                f"**{item.get('date_time', 'Not available')}** | "
                f"{item.get('slot', 'Update')} | "
                f"PDF: {item.get('latest_pdf', 'Not available')} | "
                f"Clean News: {q.get('selected_count', 'Not available')}"
            )
'''
widget.write_text(widget_code, encoding="utf-8")

text = dashboard.read_text(encoding="utf-8", errors="ignore")

if "from notification_widget import show_mepz_notification_box" not in text:
    text = text.replace(
        "import streamlit as st",
        "import streamlit as st\nfrom notification_widget import show_mepz_notification_box",
        1,
    )

# Remove old duplicated calls
text = re.sub(r"\n\s*show_mepz_notification_box\(\)\s*\n", "\n", text)

# Put notification before tabs/news section
tab_pos = text.find("st.tabs(")
if tab_pos != -1:
    line_start = text.rfind("\n", 0, tab_pos)
    text = text[:line_start+1] + "\nshow_mepz_notification_box()\n\n" + text[line_start+1:]
else:
    init_pos = text.find("init_db()")
    if init_pos != -1:
        insert_pos = init_pos + len("init_db()")
        text = text[:insert_pos] + "\nshow_mepz_notification_box()\n" + text[insert_pos:]

dashboard.write_text(text, encoding="utf-8")

print("Notification box cleaned and moved before news tabs.")
print("Backup:", backup)


