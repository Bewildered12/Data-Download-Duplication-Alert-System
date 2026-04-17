"""
ui.py — Data Download Duplication Alert System

A clean, light-mode, macOS-inspired UI matching modern scanner applications.
"""
import os
import subprocess
import sys
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QIcon, QColor, QPainter, QCursor, QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QVBoxLayout, QWidget, QFrame, QStackedWidget,
    QListWidgetItem, QSizePolicy, QScrollArea, QTableWidget,
    QTableWidgetItem, QHeaderView, QSplitter, QCheckBox, QFileDialog
)

from . import database

# ── Clean Light Palette ──────────────────────────────────────────────
_BG       = "#f3f4f6"  # Light grey background (app base)
_SURFACE  = "#ffffff"  # Pure white content areas
_TEXT     = "#1f2937"  # Dark grey text
_SUBTEXT  = "#6b7280"  # Medium grey text
_BLUE     = "#3b82f6"  # Primary action blue
_BLUE_HOV = "#2563eb"
_BORDER   = "#e5e7eb"  # Soft border lines
_RED      = "#ef4444"
_GREEN    = "#10b981"

_STYLESHEET = f"""
    QMainWindow, QDialog, QWidget {{
        background-color: {_BG};
        color: {_TEXT};
        font-family: 'Segoe UI', system-ui, sans-serif;
        font-size: 13px;
    }}
    QLabel {{ color: {_TEXT}; background: transparent; }}
    
    QFrame#whitePanel {{
        background-color: {_SURFACE};
        border-radius: 12px;
        border: 1px solid {_BORDER};
    }}
    
    QFrame#footerPanel {{
        background-color: {_SURFACE};
        border-top: 1px solid {_BORDER};
        border-bottom-left-radius: 12px;
        border-bottom-right-radius: 12px;
    }}
    
    /* Top Tabs */
    QPushButton#topTab {{
        background-color: transparent;
        color: #4b5563;
        border: none;
        border-bottom: 3px solid transparent;
        padding: 12px 24px;
        font-weight: 600;
        font-size: 14px;
        border-radius: 0px;
    }}
    QPushButton#topTab:checked {{
        color: {_BLUE};
        border-bottom: 3px solid {_BLUE};
    }}
    QPushButton#topTab:hover {{
        color: {_TEXT};
        background-color: #f9fafb;
    }}
    
    /* Action Buttons */
    QPushButton#primaryBtn {{
        background-color: {_BLUE};
        color: white;
        border: none;
        border-radius: 6px;
        padding: 10px 24px;
        font-weight: bold;
        font-size: 14px;
    }}
    QPushButton#primaryBtn:hover {{
        background-color: {_BLUE_HOV};
    }}
    
    QPushButton#secondaryBtn {{
        background-color: #e0e7ff;
        color: {_BLUE};
        border: none;
        border-radius: 6px;
        padding: 10px 24px;
        font-weight: bold;
        font-size: 14px;
    }}
    QPushButton#secondaryBtn:hover {{
        background-color: #c7d2fe;
    }}
    
    QPushButton#outlineBtn {{
        background-color: #ffffff;
        color: {_TEXT};
        border: 1px solid #d1d5db;
        border-radius: 6px;
        padding: 8px 16px;
        font-weight: 600;
    }}
    QPushButton#outlineBtn:hover {{
        background-color: #f3f4f6;
        border-color: #9ca3af;
    }}
    
    QPushButton#dangerBtn {{
        background-color: #fef2f2;
        color: {_RED};
        border: 1px solid #fca5a5;
        border-radius: 6px;
        padding: 8px 16px;
        font-weight: 600;
    }}
    QPushButton#dangerBtn:hover {{
        background-color: {_RED};
        color: white;
    }}
    
    /* Lists and Tables */
    QTableWidget, QListWidget {{
        background-color: {_SURFACE};
        color: {_TEXT};
        border: none;
        outline: none;
    }}
    QTableWidget::item, QListWidget::item {{
        padding: 8px;
        border-bottom: 1px solid #f9fafb;
    }}
    QTableWidget::item:selected, QListWidget::item:selected {{
        background-color: #eff6ff; 
        color: {_BLUE_HOV};
    }}
    QHeaderView::section {{
        background-color: {_SURFACE};
        color: {_SUBTEXT};
        padding: 6px;
        border: none;
        border-bottom: 1px solid {_BORDER};
        font-weight: 600;
        text-align: left;
    }}
    
    QLineEdit {{
        background-color: {_SURFACE};
        border: 1px solid {_BORDER};
        border-radius: 6px;
        padding: 6px 12px;
    }}
"""


class DashboardWindow(QWidget):
    toggle_monitoring = pyqtSignal()
    settings_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Duplication Alert System")
        self.setWindowFlags(Qt.WindowType.Window)
        self.resize(1100, 750)
        self.setStyleSheet(_STYLESHEET)
        
        # Data Cache
        self.queue_items = []
        self.selected_queue_id = None
        
        self._build_ui()
        self.refresh_stats()
        self.refresh_queue()
        self._load_settings()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)
        
        # ── Global Top Header ──
        header_row = QHBoxLayout()
        self.title_lbl = QLabel("System Active")
        self.title_lbl.setStyleSheet("font-weight: 800; font-size: 16px;")
        self.power_btn = QPushButton("Pause Monitoring")
        self.power_btn.setObjectName("outlineBtn")
        self.power_btn.clicked.connect(self.toggle_monitoring.emit)
        
        header_row.addStretch()
        header_row.addWidget(self.title_lbl)
        header_row.addWidget(self.power_btn)
        header_row.addStretch()
        main_layout.addLayout(header_row)
        
        # ── Main White Container ──
        self.white_panel = QFrame()
        self.white_panel.setObjectName("whitePanel")
        wp_layout = QVBoxLayout(self.white_panel)
        wp_layout.setContentsMargins(0, 0, 0, 0)
        wp_layout.setSpacing(0)
        
        # ── Top Tabs ──
        tabs_container = QWidget()
        tabs_container.setStyleSheet(f"background-color: {_SURFACE}; border-top-left-radius: 12px; border-top-right-radius: 12px; border-bottom: 1px solid {_BORDER};")
        tabs_layout = QHBoxLayout(tabs_container)
        tabs_layout.setContentsMargins(20, 0, 20, 0)
        tabs_layout.setSpacing(10)
        
        self.btn_queue = QPushButton("Duplicate Files")
        self.btn_overview = QPushButton("System Activity")
        self.btn_settings = QPushButton("Folders & Settings")
        
        for btn in (self.btn_queue, self.btn_overview, self.btn_settings):
            btn.setObjectName("topTab")
            btn.setCheckable(True)
            tabs_layout.addWidget(btn)
        tabs_layout.addStretch()
        
        wp_layout.addWidget(tabs_container)
        
        # ── Stacked Views ──
        self.stack = QStackedWidget()
        self._build_page_queue()
        self._build_page_overview()
        self._build_page_settings()
        
        wp_layout.addWidget(self.stack)
        main_layout.addWidget(self.white_panel)
        
        # Connect Navigation
        self.btn_queue.clicked.connect(lambda: self._switch_tab(0, self.btn_queue))
        self.btn_overview.clicked.connect(lambda: self._switch_tab(1, self.btn_overview))
        self.btn_settings.clicked.connect(lambda: self._switch_tab(2, self.btn_settings))
        
        # Default start
        self._switch_tab(0, self.btn_queue)

    def _switch_tab(self, index, active_btn):
        self.stack.setCurrentIndex(index)
        for btn in (self.btn_queue, self.btn_overview, self.btn_settings):
            btn.setChecked(btn == active_btn)

    # ═════════════════════════════════════════════════════════════════════
    #  Page: Duplicate Queue (The File Manager View)
    # ═════════════════════════════════════════════════════════════════════
    def _build_page_queue(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        
        # Splitter for macOS finder look
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {_BORDER}; width: 1px; }}")
        
        # Left Pane: File List
        left_widget = QWidget()
        lw_layout = QVBoxLayout(left_widget)
        lw_layout.setContentsMargins(0,0,0,0)
        
        search_row = QHBoxLayout()
        search_row.setContentsMargins(15, 10, 15, 10)
        lbl_search = QLabel("🔍 Detected Duplicates")
        lbl_search.setStyleSheet(f"color: {_SUBTEXT}; font-weight: bold;")
        search_row.addWidget(lbl_search)
        search_row.addStretch()
        lw_layout.addLayout(search_row)
        
        self.queue_list = QListWidget()
        self.queue_list.itemSelectionChanged.connect(self._on_queue_selected)
        lw_layout.addWidget(self.queue_list)
        splitter.addWidget(left_widget)
        
        # Right Pane: Specific Duplicate Details
        self.right_widget = QWidget()
        self.right_widget.setStyleSheet(f"background-color: {_SURFACE};")
        rw_layout = QVBoxLayout(self.right_widget)
        rw_layout.setContentsMargins(40, 40, 40, 40)
        
        self.det_title = QLabel("Select a duplicate to review")
        self.det_title.setStyleSheet("font-size: 20px; font-weight: bold;")
        self.det_subtitle = QLabel("Details will appear here.")
        self.det_subtitle.setStyleSheet(f"color: {_SUBTEXT}; margin-bottom: 20px;")
        
        self.det_card = QFrame()
        self.det_card.setStyleSheet(f"border: 1px solid {_BORDER}; border-radius: 8px;")
        dc_layout = QVBoxLayout(self.det_card)
        self.dc_match = QLabel("MATCHES REGISTRY ENTRY:")
        self.dc_match.setStyleSheet(f"color: {_SUBTEXT}; font-size: 11px; font-weight: bold;")
        self.dc_orig_path = QLabel("")
        self.dc_orig_path.setWordWrap(True)
        self.dc_orig_path.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.dc_orig_info = QLabel("")
        
        dc_layout.addWidget(self.dc_match)
        dc_layout.addWidget(self.dc_orig_path)
        dc_layout.addWidget(self.dc_orig_info)
        
        # Action Buttons for current selection
        act_row = QHBoxLayout()
        self.btn_keep_single = QPushButton("Keep File")
        self.btn_keep_single.setObjectName("outlineBtn")
        self.btn_keep_single.clicked.connect(self._action_keep_single)
        
        self.btn_del_single = QPushButton("Delete Duplicate")
        self.btn_del_single.setObjectName("dangerBtn")
        self.btn_del_single.clicked.connect(self._action_del_single)
        
        act_row.addWidget(self.btn_keep_single)
        act_row.addWidget(self.btn_del_single)
        act_row.addStretch()
        dc_layout.addLayout(act_row)
        
        rw_layout.addWidget(self.det_title)
        rw_layout.addWidget(self.det_subtitle)
        rw_layout.addWidget(self.det_card)
        rw_layout.addStretch()
        splitter.addWidget(self.right_widget)
        
        splitter.setSizes([350, 600])
        layout.addWidget(splitter)
        
        # ── Massive Bottom Footer Bar ──
        footer = QFrame()
        footer.setObjectName("footerPanel")
        footer.setFixedHeight(80)
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(30, 0, 30, 0)
        
        # Left Stats
        stats_v = QVBoxLayout()
        stats_v.setContentsMargins(0, 15, 0, 15)
        self.lbl_f_scan = QLabel("Monitored Folders: Active")
        self.lbl_f_scan.setStyleSheet(f"color: {_SUBTEXT}; font-size: 12px;")
        self.lbl_f_found = QLabel(f"Found 0 duplicates")
        self.lbl_f_found.setStyleSheet("font-size: 13px; font-weight: 500;")
        stats_v.addWidget(self.lbl_f_scan)
        stats_v.addWidget(self.lbl_f_found)
        f_layout.addLayout(stats_v)
        
        f_layout.addStretch()
        
        # Middle Huge Selected Indicator
        self.lbl_f_bigsize = QLabel("0.0")
        self.lbl_f_bigsize.setStyleSheet("font-size: 32px; font-weight: bold;")
        lbl_mb = QLabel("MB\\nqueued")
        lbl_mb.setStyleSheet(f"color: {_SUBTEXT}; font-size: 11px;")
        f_layout.addWidget(self.lbl_f_bigsize)
        f_layout.addWidget(lbl_mb)
        
        f_layout.addSpacing(30)
        
        self.lbl_f_count = QLabel("0")
        self.lbl_f_count.setStyleSheet("font-size: 24px; font-weight: bold;")
        lbl_files = QLabel("Files\\nqueued")
        lbl_files.setStyleSheet(f"color: {_SUBTEXT}; font-size: 11px;")
        f_layout.addWidget(self.lbl_f_count)
        f_layout.addWidget(lbl_files)
        
        f_layout.addStretch()
        
        # Right Actions
        self.btn_auto = QPushButton("Auto Select All")
        self.btn_auto.setObjectName("secondaryBtn")
        self.btn_auto.clicked.connect(self._action_keep_all)
        self.btn_auto.setText("Keep All")
        
        self.btn_review = QPushButton("🗑 Review & Remove All")
        self.btn_review.setObjectName("primaryBtn")
        self.btn_review.clicked.connect(self._action_remove_all)
        
        f_layout.addWidget(self.btn_auto)
        f_layout.addSpacing(10)
        f_layout.addWidget(self.btn_review)
        
        layout.addWidget(footer)
        self.stack.addWidget(page)
        
        # Hide right pane initially
        self.right_widget.setVisible(False)


    # ═════════════════════════════════════════════════════════════════════
    #  Page: Activity Overview
    # ═════════════════════════════════════════════════════════════════════
    def _build_page_overview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        
        h_title = QLabel("System Activity & Log")
        h_title.setStyleSheet("font-size: 32px; font-weight: 800; margin-bottom: 20px;")
        layout.addWidget(h_title)
        
        # Stats
        st_h = QHBoxLayout()
        self.stat_tracked = QLabel("0 Files Tracked")
        self.stat_tracker_sz = QLabel("0.0 MB Protected")
        for w in (self.stat_tracked, self.stat_tracker_sz):
            w.setStyleSheet(f"font-size: 16px; color: {_BLUE}; font-weight: bold; background-color: #eff6ff; padding: 15px; border-radius: 8px;")
            st_h.addWidget(w)
        st_h.addStretch()
        layout.addLayout(st_h)
        
        layout.addSpacing(30)
        lbl_act = QLabel("ACTIVITY FEED")
        lbl_act.setStyleSheet(f"color: {_SUBTEXT}; font-weight: bold; font-size: 12px;")
        layout.addWidget(lbl_act)
        self.activity_list = QListWidget()
        self.activity_list.setStyleSheet(f"border: 1px solid {_BORDER}; border-radius: 8px;")
        layout.addWidget(self.activity_list)
        
        self.stack.addWidget(page)

    # ═════════════════════════════════════════════════════════════════════
    #  Page: Settings
    # ═════════════════════════════════════════════════════════════════════
    def _build_page_settings(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        
        h_title = QLabel("Locations & Constraints")
        h_title.setStyleSheet("font-size: 32px; font-weight: 800; margin-bottom: 20px;")
        layout.addWidget(h_title)
        
        h_split = QHBoxLayout()
        h_split.setSpacing(30)
        
        # Monitored Folders
        l1 = QVBoxLayout()
        lbl_mon = QLabel("MONITORED FOLDERS")
        lbl_mon.setStyleSheet(f"color: {_SUBTEXT}; font-weight: bold;")
        l1.addWidget(lbl_mon)
        self._monitored_list = QListWidget()
        self._monitored_list.setStyleSheet(f"border: 1px solid {_BORDER}; border-radius: 8px;")
        l1.addWidget(self._monitored_list)
        
        r1 = QHBoxLayout()
        btn_add1 = QPushButton("Add Folder")
        btn_add1.setObjectName("outlineBtn")
        btn_add1.clicked.connect(self._add_monitored_folder)
        btn_rm1 = QPushButton("Remove")
        btn_rm1.setObjectName("outlineBtn")
        btn_rm1.clicked.connect(self._remove_monitored_folder)
        r1.addWidget(btn_add1)
        r1.addWidget(btn_rm1)
        r1.addStretch()
        l1.addLayout(r1)
        h_split.addLayout(l1)
        
        # Excluded Folders & Ext
        l2 = QVBoxLayout()
        lbl_exc = QLabel("EXCLUDED FOLDERS")
        lbl_exc.setStyleSheet(f"color: {_SUBTEXT}; font-weight: bold;")
        l2.addWidget(lbl_exc)
        self._folder_list = QListWidget()
        self._folder_list.setStyleSheet(f"border: 1px solid {_BORDER}; border-radius: 8px;")
        l2.addWidget(self._folder_list)
        
        r2 = QHBoxLayout()
        btn_add2 = QPushButton("Exclude Folder")
        btn_add2.setObjectName("outlineBtn")
        btn_add2.clicked.connect(self._browse_folder)
        btn_rm2 = QPushButton("Remove")
        btn_rm2.setObjectName("outlineBtn")
        btn_rm2.clicked.connect(self._remove_folder)
        r2.addWidget(btn_add2)
        r2.addWidget(btn_rm2)
        r2.addStretch()
        l2.addLayout(r2)
        
        l2.addSpacing(20)
        lbl_ign = QLabel("IGNORED EXTENSIONS")
        lbl_ign.setStyleSheet(f"color: {_SUBTEXT}; font-weight: bold;")
        l2.addWidget(lbl_ign)
        self._ext_list = QListWidget()
        self._ext_list.setStyleSheet(f"border: 1px solid {_BORDER}; border-radius: 8px;")
        self._ext_list.setFixedHeight(120)
        l2.addWidget(self._ext_list)
        
        r3 = QHBoxLayout()
        self._ext_input = QLineEdit()
        self._ext_input.setPlaceholderText(".bak, .tmp")
        btn_add3 = QPushButton("Add")
        btn_add3.setObjectName("outlineBtn")
        btn_add3.clicked.connect(self._add_ext)
        btn_rm3 = QPushButton("Remove")
        btn_rm3.setObjectName("outlineBtn")
        btn_rm3.clicked.connect(self._remove_ext)
        r3.addWidget(self._ext_input)
        r3.addWidget(btn_add3)
        r3.addWidget(btn_rm3)
        l2.addLayout(r3)
        h_split.addLayout(l2)
        
        layout.addLayout(h_split)
        self.stack.addWidget(page)

    # ═════════════════════════════════════════════════════════════════════
    #  Logic & API
    # ═════════════════════════════════════════════════════════════════════
    def refresh_stats(self):
        stats = database.get_stats()
        self.stat_tracked.setText(f"{stats['total_files']:,} Files Tracked")
        self.stat_tracker_sz.setText(f"{stats['total_size_mb']:,.1f} MB Protected")

    def refresh_queue(self):
        self.queue_list.clear()
        self.queue_items.clear()
        self.right_widget.setVisible(False)
        self.selected_queue_id = None
        
        pending = database.get_pending_queue()
        total_mb = 0.0
        
        for row in pending:
            existing_record = database.lookup_hash(row['existing_file_hash'])
            if not existing_record: continue
            
            p = row['new_file_path']
            try: sz = os.path.getsize(p) / (1024*1024)
            except: sz = 0.0
            
            total_mb += sz
            fname = os.path.basename(p)
            
            item = QListWidgetItem(f"📄 {fname}\n{sz:.1f} MB")
            item.setData(Qt.ItemDataRole.UserRole, {
                'id': row['id'],
                'new_path': p,
                'sz': sz,
                'orig': existing_record
            })
            self.queue_list.addItem(item)
            self.queue_items.append(row)
            
        count = len(self.queue_items)
        self.lbl_f_found.setText(f"Found {count} duplicates")
        self.lbl_f_bigsize.setText(f"{total_mb:.1f}")
        self.lbl_f_count.setText(f"{count}")
        
    def _on_queue_selected(self):
        items = self.queue_list.selectedItems()
        if not items:
            self.right_widget.setVisible(False)
            self.selected_queue_id = None
            return
            
        self.right_widget.setVisible(True)
        data = items[0].data(Qt.ItemDataRole.UserRole)
        self.selected_queue_id = data['id']
        
        fname = os.path.basename(data['new_path'])
        self.det_title.setText(fname)
        self.det_subtitle.setText(f"{data['sz']:.2f} MB • Downloaded recently")
        self.dc_orig_path.setText(data['orig']['local_path'])
        
        date_str = data['orig'].get('download_timestamp', 'Unknown date')
        self.dc_orig_info.setText(f"{data['orig']['file_size_mb']:.2f} MB • Indexed on {date_str}")
        
    def _action_keep_single(self):
        if self.selected_queue_id:
            database.resolve_queue_item(self.selected_queue_id, "kept")
            self.refresh_queue()
            
    def _action_del_single(self):
        if self.selected_queue_id:
            items = self.queue_list.selectedItems()
            if items:
                path = items[0].data(Qt.ItemDataRole.UserRole)['new_path']
                try: os.remove(path)
                except: pass
            database.resolve_queue_item(self.selected_queue_id, "deleted")
            self.refresh_queue()
            
    def _action_keep_all(self):
        for data in self.queue_items:
            database.resolve_queue_item(data['id'], "kept")
        self.refresh_queue()

    def _action_remove_all(self):
        for data in self.queue_items:
            try: os.remove(data['new_file_path'])
            except: pass
            database.resolve_queue_item(data['id'], "deleted")
        self.refresh_queue()

    def log_activity(self, message, level="info"):
        time_str = datetime.now().strftime("%H:%M:%S")
        icon = "🟢" if level == "info" else "🔴"
        item = QListWidgetItem(f"[{time_str}] {icon} {message}")
        if level == "warn": item.setForeground(QColor(_RED))
        
        self.activity_list.insertItem(0, item)
        if self.activity_list.count() > 50: self.activity_list.takeItem(50)

    def update_status(self, running):
        if running:
            self.title_lbl.setText("System Active")
            self.title_lbl.setStyleSheet(f"color: {_TEXT}; font-weight: 800; font-size: 16px;")
            self.power_btn.setText("Pause Monitoring")
        else:
            self.title_lbl.setText("System Paused")
            self.title_lbl.setStyleSheet(f"color: {_RED}; font-weight: 800; font-size: 16px;")
            self.power_btn.setText("Start Monitoring")
            
    # ── Settings Management ──
    def _load_settings(self):
        self._monitored_list.clear()
        for f in database.get_monitored_folders(): self._monitored_list.addItem(f)
        self._ext_list.clear()
        for ext in database.get_ignore_extensions(): self._ext_list.addItem(ext)
        self._folder_list.clear()
        for f in database.get_excluded_folders(): self._folder_list.addItem(f)

    def _add_monitored_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Add Monitored Folder")
        if folder: 
            database.add_monitored_folder(folder)
            self._load_settings()
            self.settings_changed.emit()

    def _remove_monitored_folder(self):
        if i := self._monitored_list.currentItem(): 
            database.remove_monitored_folder(i.text())
            self._load_settings()
            self.settings_changed.emit()

    def _add_ext(self):
        if e := self._ext_input.text().strip(): 
            if not e.startswith('.'): e = f".{e}"
            database.add_ignore_extension(e)
            self._ext_input.clear()
            self._load_settings()
            self.settings_changed.emit()

    def _remove_ext(self):
        if i := self._ext_list.currentItem(): 
            database.remove_ignore_extension(i.text())
            self._load_settings()
            self.settings_changed.emit()

    def _browse_folder(self):
        f = QFileDialog.getExistingDirectory(self, "Exclude Folder")
        if f: 
            database.add_excluded_folder(f)
            self._load_settings()
            self.settings_changed.emit()

    def _remove_folder(self):
        if i := self._folder_list.currentItem(): 
            database.remove_excluded_folder(i.text())
            self._load_settings()
            self.settings_changed.emit()
