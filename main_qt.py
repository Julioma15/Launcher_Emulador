# -*- coding: utf-8 -*-
import os, sys, json, subprocess
from pathlib import Path
from typing import List, Tuple
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap, QAction
from PySide6.QtWidgets import (QApplication, QMainWindow, QToolBar, QLineEdit,
    QStatusBar, QWidget, QVBoxLayout, QScrollArea, QGridLayout, QMessageBox, QDialog, QFormLayout,
    QHBoxLayout, QLineEdit as QLineEdit2, QPushButton, QFileDialog, QFrame, QLabel)

from cover_manager import CoverManager

APP_NAME = "Game Launcher (PySide6)"
COVER_SIZE = QSize(360, 540)

# =========================
# Emuladores / Plataformas
# (Se mantienen las claves porque así
#  coinciden con tu config.json)
# =========================
PLATFORMS = {
    "GameCube/Wii (Dolphin)": {
        "exts": [".iso", ".gcm", ".wbfs", ".ciso", ".gcz", ".wad", ".rvz", ".wia"],
        "emulator_key":"dolphin",
        "cmd": '{exe} -b -e "{rom}"'
    },
    "SNES (Snes9x)": {
        "exts": [".smc",".sfc",".zip"],
        "emulator_key":"snes9x",
        "cmd": '{exe} "{rom}"'
    },
    "Nintendo DS (DeSmuME)": {
        "exts": [".nds",".zip"],
        "emulator_key":"desmume",
        "cmd": '{exe} "{rom}"'
    },
    "Nintendo 64 (Project64)": {
        "exts": [".z64",".n64",".v64",".zip"],
        "emulator_key":"project64",
        "cmd": '{exe} "{rom}"'
    }
}

# =========================
# Consolas visibles (barra lateral)
# =========================
CONSOLES = [
    ("ALL",  " Todas"),
    ("GC",   " GameCube / Wii"),
    ("SNES", " Super Nintendo"),
    ("NDS",  " Nintendo DS"),
    ("N64",  " Nintendo 64"),
]

DEFAULT_CONFIG = {
    "emulators": {
        "dolphin": r"C:\Program Files\Dolphin\Dolphin.exe",
        "snes9x": r"C:\Emulators\Snes9x\snes9x.exe",
        "desmume": r"C:\Emulators\DeSmuME\desmume.exe",
        "project64": r"C:\Program Files\Project64 3.0\Project64.exe"
    },
    "rom_folders": {
        "GameCube/Wii (Dolphin)": r"D:\ROMs\GC_Wii",
        "SNES (Snes9x)": r"D:\ROMs\SNES",
        "Nintendo DS (DeSmuME)": r"D:\ROMs\NDS",
        "Nintendo 64 (Project64)": r"D:\ROMs\N64"
    }
}

def load_config(path: Path) -> dict:
    if not path.exists():
        path.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG.copy()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        QMessageBox.critical(None, APP_NAME, f"Error leyendo config.json:\n{e}")
        return DEFAULT_CONFIG.copy()

def platform_to_console_key(plat_name: str) -> str:
    """Mapea el nombre de la plataforma (clave de PLATFORMS) a la consola de la barra."""
    if "Dolphin" in plat_name:
        return "GC"
    if "SNES" in plat_name:
        return "SNES"
    if "DS" in plat_name:
        return "NDS"
    if "Nintendo 64" in plat_name:
        return "N64"
    return "ALL"

class GameCard(QFrame):
    playClicked = Signal(str)

    def __init__(self, title: str, rom_path: str, cover_path: str):
        super().__init__()
        self.setObjectName("GameCard")
        self.setProperty("hover", False)
        self.rom_path = rom_path

        # Ajuste más compacto porque ya no hay título
        self.setFixedSize(COVER_SIZE.width()+8, COVER_SIZE.height()+48)

        self.setStyleSheet('''
            QFrame#GameCard { 
                background: #1b1f24; 
                border: 1px solid #2b3138; 
                border-radius: 12px; 
            }
            QFrame#GameCard[hover="true"] { 
                border: 1px solid #3c9df6; 
            }
            QPushButton#PlayBtn { 
                background: #3c9df6; 
                color: white; 
                border: none; 
                border-bottom-left-radius: 12px; 
                border-bottom-right-radius: 12px; 
                padding: 12px; 
                font-size: 18px;
                font-weight: 700; 
            }
            QPushButton#PlayBtn:hover { 
                background: #5bb0ff; 
            }
        ''')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6,6,6,6)
        lay.setSpacing(4)

        # --- SOLO PORTADA ---
        self.cover_label = QLabel()
        self.cover_label.setFixedSize(COVER_SIZE)
        self.cover_label.setScaledContents(True)

        pix = QPixmap(cover_path)
        if not pix or pix.isNull():
            pix = QPixmap(COVER_SIZE)
            pix.fill(Qt.black)

        self.cover_label.setPixmap(pix)
        lay.addWidget(self.cover_label)

        # --- BOTÓN JUGAR ---
        self.play_btn = QPushButton("Jugar")
        self.play_btn.setObjectName("PlayBtn")
        self.play_btn.clicked.connect(lambda: self.playClicked.emit(self.rom_path))
        lay.addWidget(self.play_btn)

    # Hover
    def enterEvent(self, e): self._hover(True)
    def leaveEvent(self, e): self._hover(False)
    def _hover(self, v: bool):
        self.setProperty("hover", v)
        self.style().unpolish(self)
        self.style().polish(self)


class SettingsDialog(QDialog):
    def __init__(self, config: dict, config_path: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar rutas")
        self.config = config
        self.config_path = config_path
        self.setMinimumWidth(620)
        form = QFormLayout(self)

        # Emulators
        self.emu_inputs = {}
        for key, label in [("dolphin","Dolphin"),("snes9x","Snes9x"),("desmume","DeSmuME"),("project64","Project64")]:
            l = QLineEdit2(self.config.get("emulators", {}).get(key, ""))
            b = QPushButton("Buscar .exe")
            row = QHBoxLayout(); row.addWidget(l,1); row.addWidget(b)
            form.addRow(label, row)
            b.clicked.connect(lambda _, w=l: self._pick_exe(w))
            self.emu_inputs[key] = l

        # ROM folders
        self.rom_inputs = {}
        for platform in PLATFORMS.keys():
            l = QLineEdit2(self.config.get("rom_folders", {}).get(platform, ""))
            b = QPushButton("Elegir carpeta")
            row = QHBoxLayout(); row.addWidget(l,1); row.addWidget(b)
            form.addRow(platform, row)
            b.clicked.connect(lambda _, w=l: self._pick_dir(w))
            self.rom_inputs[platform] = l

        btns = QHBoxLayout(); save = QPushButton("Guardar"); cancel = QPushButton("Cancelar")
        btns.addStretch(1); btns.addWidget(cancel); btns.addWidget(save)
        form.addRow(btns)
        save.clicked.connect(self._save); cancel.clicked.connect(self.reject)

    def _pick_exe(self, w):
        path, _ = QFileDialog.getOpenFileName(self, "Selecciona ejecutable", "", "Ejecutables (*.exe);;Todos (*.*)")
        if path: w.setText(path)

    def _pick_dir(self, w):
        path = QFileDialog.getExistingDirectory(self, "Selecciona carpeta de ROMs")
        if path: w.setText(path)

    def _save(self):
        self.config.setdefault("emulators", {})
        self.config.setdefault("rom_folders", {})
        for k, w in self.emu_inputs.items(): self.config["emulators"][k] = w.text().strip()
        for k, w in self.rom_inputs.items(): self.config["rom_folders"][k] = w.text().strip()
        try:
            self.config_path.write_text(json.dumps(self.config, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar config.json:\n{e}")
            return
        self.accept()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME); self.resize(1280, 820)
        self.config_path = Path("config.json").absolute()
        self.config = load_config(self.config_path)
        self.cover_mgr = CoverManager(
            base_dir=Path.cwd(),
            api_key=self.config.get("api_keys", {}).get("steamgriddb", None)
        )


        # ---------------------------
        # Toolbar (arriba): buscar + config
        # ---------------------------
        tb = QToolBar(); tb.setMovable(False); self.addToolBar(tb)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar juegos...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(360)
        self.search_edit.returnPressed.connect(self.refresh_grid)
        tb.addWidget(self.search_edit)

        tb.addSeparator()
        act_set = QAction("Configurar...", self); act_set.triggered.connect(self.open_settings); tb.addAction(act_set)
        act_rescan = QAction("Volver a Buscar", self); act_rescan.triggered.connect(self.refresh_grid); tb.addAction(act_rescan)

        # ---------------------------
        # Layout principal: sidebar + área juegos
        # ---------------------------
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # BARRA LATERAL (consolas)
        self.sidebar = QWidget()
        self.sidebar.setFixedWidth(240)
        self.sidebar.setStyleSheet("""
            QWidget {
                background-color: #11161c;
                border-right: 1px solid #202833;
            }
        """)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(12, 20, 12, 20)
        sidebar_layout.setSpacing(12)

        self.console_buttons = []
        for key, label in CONSOLES:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setCheckable(True)
            btn.console_key = key
            btn.setMinimumHeight(70)
            btn.setStyleSheet("""
                QPushButton {
                    background: #1d246c;
                    color: #e8ecf1;
                    border-radius: 12px;
                    padding: 14px 22px;
                    font-size: 20px;
                    text-align: left;
                }
                QPushButton:hover { background: #2a3240; }
                QPushButton:checked { background: #3c8bff; color: white; font-weight:700; border:2px solid #5aa2ff;   }
            """)
            btn.clicked.connect(lambda _, b=btn: self.change_console(b.console_key))
            sidebar_layout.addWidget(btn)
            self.console_buttons.append(btn)

        # Seleccionar por defecto "Todos"
        self.console_buttons[0].setChecked(True)
        self.current_console = "ALL"

        # Añadir sidebar
        main_layout.addWidget(self.sidebar)

        # ÁREA DE JUEGOS
        self.games_container = QWidget()
        games_layout = QVBoxLayout(self.games_container)
        games_layout.setContentsMargins(12, 12, 12, 12)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(14)
        self.grid.setContentsMargins(4,4,4,4)
        self.scroll.setWidget(self.grid_host)

        games_layout.addWidget(self.scroll)
        main_layout.addWidget(self.games_container, 1)

        # Status bar
        self.status = QStatusBar(); self.setStatusBar(self.status)

        # Estilos generales
        self.setStyleSheet('''
            QMainWindow { background: #0f1419; }
            QToolBar { background: #11161c; border-bottom: 1px solid #202833; padding: 6px; }
            QLineEdit { background: #1b2129; color: #e6eaf0; border: 1px solid #2b3138; border-radius: 8px; padding: 6px 8px; }
            QStatusBar { background: #11161c; color: #aeb7c2; }
        ''')

        # Llenado inicial
        self.refresh_grid()

    # --- Sidebar: cambio de consola ---
    def change_console(self, console_key: str):
        self.current_console = console_key
        for btn in self.console_buttons:
            btn.setChecked(btn.console_key == console_key)
        self.refresh_grid()

    def open_settings(self):
        dlg = SettingsDialog(self.config, self.config_path, self)
        if dlg.exec():
            self.config = load_config(self.config_path)
            self.refresh_grid()

    # ---- Escaneo de ROMs (todas) ----
    def scan_all_roms(self) -> List[Tuple[str, Path, str]]:
        results = []
        for plat_name, pinfo in PLATFORMS.items():
            folder = Path(self.config.get("rom_folders", {}).get(plat_name, ""))
            if not folder.exists(): 
                continue
            exts = set(pinfo["exts"])
            ckey = platform_to_console_key(plat_name)
            for p in folder.rglob("*"):
                if p.is_file() and p.suffix.lower() in exts:
                    results.append((p.stem, p, ckey))  # (nombre, ruta, consola_key)
        return sorted(results, key=lambda x: x[0].lower())

    def refresh_grid(self):
        # borrar grid
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w: w.setParent(None)

        # obtener y filtrar
        items = self.scan_all_roms()
        query = self.search_edit.text().strip().lower()
        if self.current_console != "ALL":
            items = [it for it in items if it[2] == self.current_console]
        if query:
            items = [it for it in items if query in it[0].lower()]

        # pintar cards
        cols = 3; row = col = 0; count = 0
        for title, rom_path, _ckey in items:
            cover_path = self.cover_mgr.ensure_cover(title)
            card = GameCard(title, str(rom_path), cover_path)
            card.playClicked.connect(self.launch_rom)
            self.grid.addWidget(card, row, col)
            col += 1
            if col >= cols: col = 0; row += 1
            count += 1
        self.status.showMessage(f"{count} juego(s)")

    def launch_rom(self, rom_path: str):
        # Determinar plataforma por extensión + carpeta (rápido y suficiente)
        plat_key = None
        for plat_name, pinfo in PLATFORMS.items():
            exts = set(pinfo["exts"])
            if Path(rom_path).suffix.lower() in exts:
                plat_key = plat_name
                break
        # fallback: si no detecta por extensión, usa consola seleccionada
        if not plat_key:
            # Mapea consola a una plataforma por nombre
            mapping = {
                "GC": "GameCube/Wii (Dolphin)",
                "SNES": "SNES (Snes9x)",
                "NDS": "Nintendo DS (DeSmuME)",
                "N64": "Nintendo 64 (Project64)",
                "ALL": None
            }
            plat_key = mapping.get(self.current_console)

        if not plat_key:
            QMessageBox.critical(self, APP_NAME, "No se pudo determinar el emulador para este juego.")
            return

        pinfo = PLATFORMS[plat_key]
        emu_key = pinfo["emulator_key"]
        exe_path = Path(self.config.get("emulators", {}).get(emu_key, ""))
        if not exe_path.exists():
            QMessageBox.critical(self, APP_NAME, f"No se encontró el emulador '{emu_key}'. Abre Configurar...")
            return
        if not Path(rom_path).exists():
            QMessageBox.critical(self, APP_NAME, f"No se encontró el ROM:\n{rom_path}")
            return

        cmd = pinfo["cmd"].format(exe=str(exe_path), rom=rom_path)
        try:
            creationflags = 0x00000008  # DETACHED_PROCESS
            subprocess.Popen(cmd, cwd=str(exe_path.parent), creationflags=creationflags)
            self.status.showMessage(f"Lanzando: {Path(rom_path).stem}")
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"No se pudo lanzar el juego:\n{e}")

    # ---- Esc / salir de fullscreen ----
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.close()

def main():
    os.chdir(Path(__file__).parent)
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
