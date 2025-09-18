import sys
import os
import json
import requests
import logging
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QLineEdit, QToolBar,
    QAction, QDockWidget, QWidget, QVBoxLayout, QPushButton, QTabWidget
)
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEnginePage
from PyQt5.QtCore import QUrl, Qt, QSize
from PyQt5.QtGui import QIcon

# Set up logging
log_file = "LOG.txt"
logging.basicConfig(
    filename=log_file,
    level=logging.DEBUG,  # You can change this to ERROR for less verbosity
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger()

class Browser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OpenPyBrowser")
        self.setGeometry(100, 100, 1200, 800)

        # Tab widget to hold multiple tabs
        self.tabs = QTabWidget(self)
        self.setCentralWidget(self.tabs)

        # Toolbar
        self.navbar = QToolBar()
        self.addToolBar(self.navbar)

        back_btn = QAction("Back", self)
        back_btn.triggered.connect(self.navigate_back)
        self.navbar.addAction(back_btn)

        forward_btn = QAction("Forward", self)
        forward_btn.triggered.connect(self.navigate_forward)
        self.navbar.addAction(forward_btn)

        reload_btn = QAction("Reload", self)
        reload_btn.triggered.connect(self.reload_page)
        self.navbar.addAction(reload_btn)

        home_btn = QAction("Home", self)
        home_btn.triggered.connect(self.navigate_home)
        self.navbar.addAction(home_btn)

        new_tab_btn = QAction("New Tab", self)
        new_tab_btn.triggered.connect(self.new_tab)
        self.navbar.addAction(new_tab_btn)

        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        self.navbar.addWidget(self.url_bar)

        sidebar_toggle_btn = QAction("Toggle Sidebar", self)
        sidebar_toggle_btn.triggered.connect(self.toggle_sidebar)
        self.navbar.addAction(sidebar_toggle_btn)

        # Sidebar
        self.sidebar = QDockWidget("Sidebar", self)
        self.sidebar.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.sidebar_content = QWidget()
        self.sidebar_layout = QVBoxLayout()
        self.sidebar_layout.setSpacing(4)
        self.sidebar_layout.setContentsMargins(4, 4, 4, 4)
        self.sidebar_content.setLayout(self.sidebar_layout)
        self.sidebar.setWidget(self.sidebar_content)
        self.addDockWidget(Qt.RightDockWidgetArea, self.sidebar)

        # Dictionary for saved pages
        self.saved_pages = {}

        # Storage paths
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.save_file = os.path.join(base_dir, "saved_pages.json")
        self.favicon_dir = os.path.join(base_dir, "favicons")
        os.makedirs(self.favicon_dir, exist_ok=True)

        # Load saved pages
        self.load_saved_pages()

        self.navigate_home()

        # Context menu
        self.tabs.currentChanged.connect(self.update_url_bar)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)

    def new_tab(self):
        # Create a new tab with a blank page
        new_browser = QWebEngineView()
        new_browser.setUrl(QUrl("https://www.google.com"))
        new_browser.loadFinished.connect(self.inject_js)
        new_tab_index = self.tabs.addTab(new_browser, "New Tab")
        self.tabs.setCurrentIndex(new_tab_index)

    def navigate_home(self):
        current_directory = os.path.dirname(os.path.abspath(__file__))
        homepage_path = os.path.join(current_directory, "index.html")

        if os.path.exists(homepage_path):
            current_browser = self.tabs.currentWidget()
            current_browser.setUrl(QUrl.fromLocalFile(homepage_path))
        else:
            current_browser = self.tabs.currentWidget()
            current_browser.setUrl(QUrl("https://www.google.com"))

    def navigate_to_url(self):
        url = self.url_bar.text()
        if not url.startswith("http"):
            url = "http://" + url
        current_browser = self.tabs.currentWidget()
        current_browser.setUrl(QUrl(url))

    def update_url_bar(self):
        current_browser = self.tabs.currentWidget()
        self.url_bar.setText(current_browser.url().toString())

    def toggle_sidebar(self):
        if self.sidebar.isVisible():
            self.sidebar.hide()
        else:
            self.sidebar.show()

    def close_tab(self, index):
        if self.tabs.count() > 1:
            self.tabs.removeTab(index)
        else:
            logger.warning("Cannot close the last tab!")

    def load_saved_pages(self):
        if os.path.exists(self.save_file):
            try:
                with open(self.save_file, "r") as f:
                    urls = json.load(f)
                for url in urls:
                    self.add_sidebar_button(url, use_cache=True)
            except Exception as e:
                logger.error(f"Failed to load saved pages: {e}")

    def save_pages_to_file(self):
        try:
            with open(self.save_file, "w") as f:
                json.dump(list(self.saved_pages.keys()), f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save pages to file: {e}")

    def save_page_to_sidebar(self):
        current_url = self.tabs.currentWidget().url().toString()

        if current_url in self.saved_pages:
            logger.info(f"Page {current_url} is already saved.")
            return

        self.add_sidebar_button(current_url, use_cache=False)
        self.save_pages_to_file()

    def add_sidebar_button(self, url, use_cache=True):
        button = QPushButton()
        button.setToolTip(url)
        button.setFixedSize(48, 48)  # square buttons
        button.setIconSize(QSize(32, 32))  # favicon size
        button.clicked.connect(lambda _, u=url: self.open_saved_page(u))

        favicon_path = os.path.join(self.favicon_dir, self.sanitize_filename(url) + ".png")

        if use_cache and os.path.exists(favicon_path):
            button.setIcon(QIcon(favicon_path))
        else:
            try:
                qurl = QUrl(url)
                base_url = qurl.scheme() + "://" + qurl.host()
                favicon_url = base_url + "/favicon.ico"

                r = requests.get(favicon_url, timeout=5)
                if r.status_code == 200 and r.content:
                    with open(favicon_path, "wb") as f:
                        f.write(r.content)
                    button.setIcon(QIcon(favicon_path))
                else:
                    button.setText("★")  # fallback if favicon not found
            except Exception as e:
                logger.error(f"Favicon fetch failed for {url}: {e}")
                button.setText("★")  # simple fallback

        self.saved_pages[url] = button
        self.sidebar_layout.addWidget(button)

    def sanitize_filename(self, url):
        return "".join(c for c in url if c.isalnum())

    def open_saved_page(self, url):
        current_browser = self.tabs.currentWidget()
        current_browser.setUrl(QUrl(url))

    def inject_js(self):
        # Get the current browser (QWebEngineView)
        current_browser = self.tabs.currentWidget()

        # Create the JavaScript for the support button
        js_script = self.add_support_button()

        # Execute the JavaScript on the current page
        page = current_browser.page()  # Get the page of the current browser
        page.runJavaScript(js_script)  # Execute JS on the page

    def add_support_button(self):
        # JavaScript to create a button at the top of the page
        script = """
        (function() {
            // Create the button
            var button = document.createElement('button');
            button.innerText = 'Support This Project!';
            button.style.position = 'fixed';
            button.style.top = '10px';
            button.style.left = '10px';
            button.style.padding = '10px';
            button.style.fontSize = '16px';
            button.style.backgroundColor = '#4CAF50';
            button.style.color = 'white';
            button.style.border = 'none';
            button.style.borderRadius = '5px';
            button.style.zIndex = '1000';

            // Link to your support page
            button.onclick = function() {
                window.open('https://www.yoursupportsite.com', '_blank');
            };

            // Append the button to the body
            document.body.appendChild(button);
        })();
        """
        return script


if __name__ == '__main__':
    app = QApplication(sys.argv)
    QApplication.setApplicationName("OpenPyBrowser")
    window = Browser()
    window.show()
    sys.exit(app.exec_())
