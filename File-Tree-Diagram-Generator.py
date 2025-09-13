import os
import sys
import re
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QMainWindow, QTreeView, QFileSystemModel,
                             QVBoxLayout, QHBoxLayout, QWidget, QPushButton, 
                             QLineEdit, QLabel, QMessageBox, QSplitter, QTextEdit,
                             QTabWidget, QGroupBox, QCheckBox, QSpinBox, QFileDialog,
                             QProgressBar, QStatusBar, QComboBox, QSizePolicy, QToolButton)
from PyQt5.QtCore import Qt, QDir, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QTextCursor, QIcon, QPalette, QColor

class RegexHelpDialog(QMessageBox):
    """正则表达式帮助对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("正则表达式帮助")
        self.setIcon(QMessageBox.Information)
        self.setStandardButtons(QMessageBox.Ok)
        
        help_text = """
        <h3>正则表达式排除模式使用指南</h3>
        
        <p>使用正则表达式可以排除不需要显示在树状图中的文件和文件夹。</p>
        
        <h4>常用示例：</h4>
        <ul>
            <li><b>^\\.</b> - 排除所有隐藏文件和文件夹（以点开头）</li>
            <li><b>__pycache__</b> - 排除名为"__pycache__"的文件夹</li>
            <li><b>\\.pyc$</b> - 排除所有.pyc结尾的文件</li>
            <li><b>\\.DS_Store$</b> - 排除.DS_Store文件（macOS系统文件）</li>
            <li><b>node_modules</b> - 排除node_modules文件夹</li>
            <li><b>\\.(log|tmp|bak)$</b> - 排除.log、.tmp和.bak文件</li>
        </ul>
        
        <h4>基本语法：</h4>
        <ul>
            <li><b>^</b> - 匹配字符串开始</li>
            <li><b>$</b> - 匹配字符串结束</li>
            <li><b>.</b> - 匹配任意字符（除换行符）</li>
            <li><b>*</b> - 匹配前一个字符0次或多次</li>
            <li><b>+</b> - 匹配前一个字符1次或多次</li>
            <li><b>?</b> - 匹配前一个字符0次或1次</li>
            <li><b>|</b> - 或操作，匹配多个模式之一</li>
            <li><b>()</b> - 分组</li>
            <li><b>[]</b> - 字符集，匹配方括号中的任意字符</li>
        </ul>
        
        <p>多个模式可以用竖线 <b>|</b> 分隔，例如：<b>^\\.|__pycache__|\\.pyc$</b></p>
        
        <p>注意：正则表达式默认区分大小写。如需忽略大小写，可使用(?i)前缀，例如：<b>(?i)readme</b> 会匹配README、readme等。</p>
        """
        
        self.setTextFormat(Qt.RichText)
        self.setText(help_text)

class TreeGeneratorThread(QThread):
    """用于在后台生成目录树的线程"""
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, directory, max_depth, show_hidden, exclude_patterns):
        super().__init__()
        self.directory = directory
        self.max_depth = max_depth
        self.show_hidden = show_hidden
        self.exclude_patterns = exclude_patterns

    def run(self):
        try:
            tree_text = self.get_directory_tree(
                self.directory, 
                max_depth=self.max_depth, 
                show_hidden=self.show_hidden,
                exclude_patterns=self.exclude_patterns
            )
            self.finished.emit(tree_text)
        except Exception as e:
            self.error.emit(str(e))

    def get_directory_tree(self, directory, prefix="", max_depth=10, current_depth=0, 
                        show_hidden=False, exclude_patterns=None):
        """生成目录的树状结构文本"""
        # 如果是根目录，先添加目录名称
        if current_depth == 0:
            root_name = os.path.basename(directory)
            if not root_name:  # 处理根目录的情况（如C:/）
                root_name = directory.rstrip(os.path.sep)
                root_name = os.path.basename(root_name)
                if not root_name:  # 如果还是空，使用完整路径
                    root_name = directory
            output = root_name + "/\n"
        else:
            output = ""
        
        if current_depth > max_depth:
            return output + prefix + "└── [深度限制]\n"
        
        try:
            items = sorted(os.listdir(directory), key=lambda x: (not os.path.isdir(os.path.join(directory, x)), x.lower()))
        except PermissionError:
            return output + prefix + "└── [权限拒绝]\n"
        
    # 过滤隐藏文件（如果需要）
        if not show_hidden:
            items = [item for item in items if not item.startswith('.')]
    
    # 应用排除模式
        if exclude_patterns:
            filtered_items = []
            for item in items:
                exclude = False
                for pattern in exclude_patterns:
                    if pattern and re.search(pattern, item):
                        exclude = True
                        break
                if not exclude:
                    filtered_items.append(item)
            items = filtered_items
    
        for index, item in enumerate(items):
            item_path = os.path.join(directory, item)
            is_last = index == len(items) - 1
        
        # 对于根目录的子项，使用不同的前缀
            if current_depth == 0:
                if is_last:
                    connector = "└── "
                    new_prefix = prefix + "    "
                else:
                    connector = "├── "
                    new_prefix = prefix + "│   "
            else:
                if is_last:
                    connector = "└── "
                    new_prefix = prefix + "    "
                else:
                    connector = "├── "
                    new_prefix = prefix + "│   "
        
        # 添加文件/文件夹图标指示
            if os.path.isdir(item_path):
                item_display = f"{item}/"
            else:
                item_display = item
            
            output += prefix + connector + item_display + "\n"
        
            if os.path.isdir(item_path):
                self.progress.emit(index + 1)
                output += self.get_directory_tree(
                    item_path, new_prefix, max_depth, 
                    current_depth + 1, show_hidden, exclude_patterns
                )
            
        return output


class FileTreeGenerator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.generator_thread = None
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('文件树状图生成器与创建工具')
        self.setGeometry(100, 100, 1400, 900)
        
        # 设置应用图标（如果有的话）
        try:
            self.setWindowIcon(QIcon('app_icon.png'))
        except:
            pass
        
        # 创建中央部件和主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # 创建状态栏
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.statusBar.addPermanentWidget(self.progress_bar)
        
        # 创建选项卡
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)
        
        # 第一个选项卡：生成树状图
        self.tab_generate = QWidget()
        self.tabs.addTab(self.tab_generate, "生成树状图")
        self.setup_generate_tab()
        
        # 第二个选项卡：从树状图创建
        self.tab_create = QWidget()
        self.tabs.addTab(self.tab_create, "从树状图创建")
        self.setup_create_tab()
        
    def setup_generate_tab(self):
        layout = QVBoxLayout(self.tab_generate)
        
        # 创建路径选择区域
        path_group = QGroupBox("目录选择")
        path_layout = QHBoxLayout(path_group)
        self.path_label = QLabel('目录路径:')
        self.path_input = QLineEdit()
        self.path_input.setText(str(Path.home()))
        self.browse_button = QPushButton('浏览...')
        self.browse_button.clicked.connect(self.browse_directory)
        
        path_layout.addWidget(self.path_label)
        path_layout.addWidget(self.path_input, 1)
        path_layout.addWidget(self.browse_button)
        
        # 创建选项区域
        options_group = QGroupBox("选项")
        options_layout = QVBoxLayout(options_group)
        
        # 第一行选项
        options_row1 = QHBoxLayout()
        self.include_hidden = QCheckBox('包含隐藏文件')
        self.include_hidden.setChecked(False)
        self.depth_label = QLabel('最大深度:')
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 20)
        self.depth_spin.setValue(5)
        
        options_row1.addWidget(self.include_hidden)
        options_row1.addStretch()
        options_row1.addWidget(self.depth_label)
        options_row1.addWidget(self.depth_spin)
        
        # 第二行选项 - 排除模式
        options_row2 = QHBoxLayout()
        self.exclude_label = QLabel('排除模式 (正则表达式):')
        self.exclude_input = QLineEdit()
        self.exclude_input.setPlaceholderText("例如: ^\\.|__pycache__|\\.pyc$  (点击右侧?按钮查看帮助)")
        
        # 创建帮助按钮
        self.regex_help_button = QToolButton()
        self.regex_help_button.setText('?')
        self.regex_help_button.setToolTip('显示正则表达式帮助')
        self.regex_help_button.clicked.connect(self.show_regex_help)
        
        # 创建常用模式下拉菜单
        self.preset_patterns = QComboBox()
        self.preset_patterns.addItem("选择常用排除模式...")
        self.preset_patterns.addItem("排除隐藏文件和缓存", "^\\.|__pycache__")
        self.preset_patterns.addItem("排除Python相关文件", "__pycache__|\\.pyc$|\\.pyo$")
        self.preset_patterns.addItem("排除Node.js相关文件", "node_modules|\\.npm|package-lock\\.json")
        self.preset_patterns.addItem("排除临时和备份文件", "\\.tmp$|\\.bak$|\\.swp$")
        self.preset_patterns.addItem("排除系统文件", "\\.DS_Store$|Thumbs\\.db")
        self.preset_patterns.currentIndexChanged.connect(self.apply_preset_pattern)
        
        options_row2.addWidget(self.exclude_label)
        options_row2.addWidget(self.exclude_input, 1)
        options_row2.addWidget(self.regex_help_button)
        options_row2.addWidget(self.preset_patterns)
        
        options_layout.addLayout(options_row1)
        options_layout.addLayout(options_row2)
        
        # 创建按钮区域
        button_layout = QHBoxLayout()
        self.generate_button = QPushButton('生成树状图')
        self.generate_button.clicked.connect(self.generate_tree)
        self.generate_button.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; }")
        
        self.copy_button = QPushButton('复制到剪贴板')
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        self.copy_button.setEnabled(False)
        
        self.save_button = QPushButton('保存到文件')
        self.save_button.clicked.connect(self.save_to_file)
        self.save_button.setEnabled(False)
        
        button_layout.addWidget(self.generate_button)
        button_layout.addWidget(self.copy_button)
        button_layout.addWidget(self.save_button)
        
        # 创建分割器，左侧显示文件树，右侧显示文本树状图
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧文件树视图
        self.tree_view = QTreeView()
        self.model = QFileSystemModel()
        self.model.setRootPath('')
        self.model.setFilter(QDir.AllEntries | QDir.Hidden | QDir.NoDotAndDotDot)
        self.tree_view.setModel(self.model)
        self.tree_view.setSortingEnabled(True)
        self.tree_view.doubleClicked.connect(self.on_tree_view_double_clicked)
        
        # 右侧文本树状图显示
        self.text_output = QTextEdit()
        self.text_output.setFont(QFont("Consolas" if sys.platform == "win32" else "Monospace", 10))
        self.text_output.setPlaceholderText("树状图将在这里显示...")
        
        splitter.addWidget(self.tree_view)
        splitter.addWidget(self.text_output)
        splitter.setSizes([400, 600])
        
        # 添加到布局
        layout.addWidget(path_group)
        layout.addWidget(options_group)
        layout.addLayout(button_layout)
        layout.addWidget(splitter, 1)
        
    def setup_create_tab(self):
        layout = QVBoxLayout(self.tab_create)
        
        # 创建目标路径选择区域
        target_group = QGroupBox("目标位置")
        target_layout = QHBoxLayout(target_group)
        self.target_label = QLabel('目标路径:')
        self.target_input = QLineEdit()
        self.target_input.setText(str(Path.home()))
        self.target_browse_button = QPushButton('浏览...')
        self.target_browse_button.clicked.connect(self.browse_target_directory)
        
        target_layout.addWidget(self.target_label)
        target_layout.addWidget(self.target_input, 1)
        target_layout.addWidget(self.target_browse_button)
        
        # 树状图输入区域
        tree_input_group = QGroupBox("树状图描述")
        tree_input_layout = QVBoxLayout(tree_input_group)
        self.tree_input = QTextEdit()
        self.tree_input.setFont(QFont("Consolas" if sys.platform == "win32" else "Monospace", 10))
        self.tree_input.setPlaceholderText("粘贴或输入树状图描述，例如:\n项目名称/\n├── 文件夹1/\n│   ├── 文件1.txt\n│   └── 文件2.py\n└── 文件夹2/\n    └── 子文件夹/\n        └── 文件3.md")
        
        tree_input_layout.addWidget(self.tree_input)
        
        # 文件类型选项
        file_options_group = QGroupBox("文件创建选项")
        file_options_layout = QHBoxLayout(file_options_group)
        self.file_type_label = QLabel('默认文件类型:')
        self.file_type_combo = QComboBox()
        self.file_type_combo.addItems(["空文件", "带有基本注释的文件", "示例内容"])
        self.overwrite_files = QCheckBox('覆盖现有文件')
        self.overwrite_files.setChecked(False)
        
        file_options_layout.addWidget(self.file_type_label)
        file_options_layout.addWidget(self.file_type_combo)
        file_options_layout.addStretch()
        file_options_layout.addWidget(self.overwrite_files)
        
        # 创建按钮区域
        create_button_layout = QHBoxLayout()
        self.create_button = QPushButton('创建文件结构')
        self.create_button.clicked.connect(self.create_structure)
        self.create_button.setStyleSheet("QPushButton { background-color: #2196F3; color: white; }")
        
        self.load_button = QPushButton('从文件加载')
        self.load_button.clicked.connect(self.load_tree_from_file)
        
        self.clear_button = QPushButton('清空输入')
        self.clear_button.clicked.connect(self.clear_tree_input)
        
        create_button_layout.addWidget(self.create_button)
        create_button_layout.addWidget(self.load_button)
        create_button_layout.addWidget(self.clear_button)
        
        # 添加到布局
        layout.addWidget(target_group)
        layout.addWidget(tree_input_group, 1)
        layout.addWidget(file_options_group)
        layout.addLayout(create_button_layout)
        
    def show_regex_help(self):
        """显示正则表达式帮助对话框"""
        dialog = RegexHelpDialog(self)
        dialog.exec_()
    
    def apply_preset_pattern(self, index):
        """应用预设的正则表达式模式"""
        if index > 0:  # 不是"选择常用排除模式..."选项
            pattern = self.preset_patterns.itemData(index)
            self.exclude_input.setText(pattern)
            self.preset_patterns.setCurrentIndex(0)  # 重置下拉菜单
            
    def browse_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择目录", self.path_input.text())
        if directory:
            self.path_input.setText(directory)
            # 更新树状视图
            self.tree_view.setRootIndex(self.model.index(directory))
    
    def browse_target_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择目标目录", self.target_input.text())
        if directory:
            self.target_input.setText(directory)
    
    def on_tree_view_double_clicked(self, index):
        path = self.model.filePath(index)
        if os.path.isdir(path):
            self.path_input.setText(path)
    
    def generate_tree(self):
        directory = self.path_input.text().strip()
        if not directory or not os.path.exists(directory):
            QMessageBox.warning(self, "错误", "目录不存在或路径无效")
            return
            
        max_depth = self.depth_spin.value()
        show_hidden = self.include_hidden.isChecked()
        
        # 获取排除模式
        exclude_patterns = []
        exclude_text = self.exclude_input.text().strip()
        if exclude_text:
            exclude_patterns = [pattern.strip() for pattern in exclude_text.split('|') if pattern.strip()]
        
        # 禁用生成按钮，启用进度条
        self.generate_button.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.statusBar.showMessage("正在生成目录树...")
        
        # 使用线程生成目录树
        self.generator_thread = TreeGeneratorThread(directory, max_depth, show_hidden, exclude_patterns)
        self.generator_thread.progress.connect(self.update_progress)
        self.generator_thread.finished.connect(self.on_tree_generated)
        self.generator_thread.error.connect(self.on_tree_generation_error)
        self.generator_thread.start()
    
    def update_progress(self, value):
        self.progress_bar.setValue(value)
    
    def on_tree_generated(self, tree_text):
        self.text_output.setPlainText(tree_text)
        self.copy_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.generate_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.statusBar.showMessage("目录树生成完成")
        
    def on_tree_generation_error(self, error_msg):
        QMessageBox.critical(self, "错误", f"生成目录树时出错: {error_msg}")
        self.generate_button.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.statusBar.showMessage("生成失败")
    
    def copy_to_clipboard(self):
        clipboard = QApplication.clipboard()
        clipboard.setText(self.text_output.toPlainText())
        self.statusBar.showMessage("树状图已复制到剪贴板", 3000)
    
    def save_to_file(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存树状图", 
            os.path.join(self.path_input.text(), "directory_tree.txt"),
            "文本文件 (*.txt);;所有文件 (*)"
        )
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.text_output.toPlainText())
                self.statusBar.showMessage(f"树状图已保存到 {file_path}", 3000)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存文件时出错: {str(e)}")
    
    def load_tree_from_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "加载树状图", 
            "", "文本文件 (*.txt);;所有文件 (*)"
        )
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.tree_input.setPlainText(content)
                self.statusBar.showMessage(f"已从文件加载树状图: {file_path}", 3000)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"读取文件时出错: {str(e)}")
    
    def clear_tree_input(self):
        self.tree_input.clear()
    
    def create_structure(self):
        tree_text = self.tree_input.toPlainText().strip()
        if not tree_text:
            QMessageBox.warning(self, "错误", "请输入树状图描述")
            return
            
        target_dir = self.target_input.text().strip()
        if not target_dir or not os.path.exists(target_dir):
            QMessageBox.warning(self, "错误", "目标目录不存在或路径无效")
            return
        
        # 确认操作
        reply = QMessageBox.question(
            self, "确认创建", 
            "将在目标目录创建文件结构，是否继续?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
            
        try:
            created_count = self.parse_and_create_tree(tree_text, target_dir)
            QMessageBox.information(
                self, "成功", 
                f"文件结构已成功创建!\n创建了 {created_count['dirs']} 个目录和 {created_count['files']} 个文件"
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"创建文件结构时出错: {str(e)}")
    
    def parse_and_create_tree(self, tree_text, base_path):
        """解析树状图文本并创建相应的文件和文件夹"""
        lines = tree_text.split('\n')
        if not lines:
            return {'dirs': 0, 'files': 0}
            
        # 统计创建的文件和文件夹数量
        counts = {'dirs': 0, 'files': 0}
        
        # 第一行通常是根目录名称
        root_name = lines[0].strip().rstrip('/')
        root_path = os.path.join(base_path, root_name)
        
        # 创建根目录（如果不存在）
        if not os.path.exists(root_path):
            os.makedirs(root_path)
            counts['dirs'] += 1
        
        # 用于跟踪当前层级和父目录
        stack = [(root_path, -1)]  # (path, indentation_level)
        
        for line in lines[1:]:
            if not line.strip():
                continue
                
            # 计算缩进级别
            indent = 0
            for char in line:
                if char in [' ', '│', '├', '└', '─']:
                    indent += 1
                else:
                    break
                    
            # 清理行内容，移除树状图符号
            clean_line = re.sub(r'^[│├└──\s]*', '', line).strip()
            if not clean_line:
                continue
                
            # 找到适当的父目录
            while stack and stack[-1][1] >= indent:
                stack.pop()
                
            if not stack:
                break
                
            parent_path, _ = stack[-1]
            item_name = clean_line.rstrip('/')
            item_path = os.path.join(parent_path, item_name)
            
            # 确定是文件还是文件夹
            if clean_line.endswith('/') or ('.' not in item_name) or os.path.isdir(item_path):
                # 是文件夹
                if not os.path.exists(item_path):
                    os.makedirs(item_path)
                    counts['dirs'] += 1
                stack.append((item_path, indent))
            else:
                # 是文件
                if not os.path.exists(item_path) or self.overwrite_files.isChecked():
                    # 根据选择创建不同类型的文件内容
                    file_content = self.get_file_content(item_name)
                    with open(item_path, 'w', encoding='utf-8') as f:
                        f.write(file_content)
                    counts['files'] += 1
        
        return counts
    
    def get_file_content(self, filename):
        """根据文件名和用户选择返回文件内容"""
        file_type = self.file_type_combo.currentText()
        
        if file_type == "空文件":
            return ""
        elif file_type == "带有基本注释的文件":
            return f"# {filename}\n# 自动创建于 {os.path.basename(__file__)}\n\n"
        else:  # 示例内容
            ext = os.path.splitext(filename)[1].lower()
            if ext in ['.py']:
                return f'"""\n{filename}\n自动创建的文件\n"""\n\ndef main():\n    print("Hello from {filename}")\n\n\nif __name__ == "__main__":\n    main()\n'
            elif ext in ['.js', '.ts']:
                return f"// {filename}\n// 自动创建的文件\n\nfunction main() {{\n    console.log('Hello from {filename}');\n}}\n\nmain();\n"
            elif ext in ['.html', '.htm']:
                return f'<!DOCTYPE html>\n<html>\n<head>\n    <title>{filename}</title>\n</head>\n<body>\n    <h1>{filename}</h1>\n    <p>自动创建的文件</p>\n</body>\n</html>'
            elif ext in ['.css']:
                return f"/* {filename} */\n/* 自动创建的样式表 */\n\nbody {{\n    font-family: Arial, sans-serif;\n    margin: 20px;\n}}\n"
            elif ext in ['.md', '.markdown']:
                return f"# {filename}\n\n自动创建的文件\n"
            else:
                return f"# {filename}\n# 自动创建的文件\n\n"


if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle('Fusion')
    
    # 创建并显示窗口
    window = FileTreeGenerator()
    window.show()
    
    sys.exit(app.exec_())