<div align="center">
  <h1>Data Download Duplication Alert System (DDDAS)</h1>
  <p>A lightweight, background desktop application that monitors file downloads, calculates unique SHA-256 fingerprints, and alerts you when a duplicate dataset is detected.</p>

  [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
  [![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
</div>

---

## 📌 Overview

DDDAS is designed to save storage space and reduce confusion by silently monitoring your local file system. Whenever a new file is downloaded or added, the application computes its SHA-256 hash in the background and instantly alerts you if an identical file already exists on your system.

### ✨ Key Features
- **Real-Time Monitoring**: Automatically watches specified download directories using the `watchdog` library.
- **Silent Background Processing**: Lives quietly in your system tray without interrupting your work.
- **Accurate Duplication Detection**: Uses robust SHA-256 hashing to ensure accuracy regardless of file names.
- **Lightweight & Efficient**: Uses multi-threading (`QThread`) so your system performance isn't affected.
- **Historical Scanning**: Includes a command-line crawler to scan and index your existing files.

## 🚀 Quick Start

### Prerequisites
- Python 3.11 or higher
- The application UI is built using `PyQt6`.

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/bewildered12/Data-Download-Duplication-Alert-System.git
   cd Data-Download-Duplication-Alert-System
   ```

2. **Install dependencies:**
   *(It is highly recommended to use a virtual environment)*
   ```bash
   python -m pip install -r requirements.txt
   ```

## 🛠️ Usage

### Launching the Application
You can start the background system tray application using one of the following commands:

```bash
# Using the run script
python run.py

# Or running it as a module
python -m ddas
```

Once running, the DDDAS icon will appear in your **System Tray**.
- **Double-click** the tray icon to open the Settings pane.
- **Right-click** for quick actions: Start/Stop Monitoring, Settings, or Quit.

### Pre-Indexing Existing Files
To make the detection robust right from the start, you can pre-populate the registry with your existing files. Run the provided crawler script, pointing it to your existing directories:

```bash
python -m ddas.crawler "C:\path\to\shared\drive"
```

## 📂 Architecture & Structure

```text
DDDAS/
├── run.py                  # Application entry point
├── requirements.txt        # Detailed Python dependencies
├── README.md               # Documentation
├── ddas/                   # Core Application Package
│   ├── __init__.py
│   ├── __main__.py         # Enables module execution
│   ├── main.py             # System tray lifecycle & orchestration
│   ├── database.py         # SQLite connection & registry management
│   ├── hasher.py           # Background SHA-256 computation engine
│   ├── monitor.py          # Watchdog file-system events
│   ├── crawler.py          # Initial folder indexer (CLI)
│   └── ui.py               # Settings & Alert dialogs (PyQt6)
└── docs/                   # Additional Development Docs
    └── implementation_plan.md
```

## 🤝 Contributing

Contributions are what make the open-source community such an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

1. Fork the Project.
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request.

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
