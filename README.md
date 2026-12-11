
# Huffman Studio

基于哈夫曼编码的文本无损压缩与数据结构可视化实验平台。

![Python](https://img.shields.io/badge/Python-3.15-blue)
![PySide6](https://img.shields.io/badge/GUI-PySide6-green)
![Tests](https://img.shields.io/badge/Tests-318%20passed-brightgreen)
![Version](https://img.shields.io/badge/Version-1.0.0-orange)
![Platform](https://img.shields.io/badge/Platform-Windows-blue)

## 1. 项目简介

Huffman Studio 是一个面向数据结构课程设计的文本无损压缩系统。

项目以哈夫曼编码算法为核心，自主实现三种优先队列、
哈夫曼树构建、编码生成、位级读写以及自定义压缩文件格式。

在传统命令行压缩程序的基础上，项目使用 PySide6
构建图形用户界面，支持编码分析、哈夫曼树可视化、
数据结构性能对比和实验结果导出。

通过统一的业务服务层，实现命令行、图形界面及独立实验脚本
之间的业务逻辑复用，并建立完整的自动化测试体系。

## 2. 主要功能

### 2.1 文件压缩

- 支持 UTF-8 TXT 文本文件。
- 支持三种优先队列构建哈夫曼树。
- 自定义 HUF1 压缩文件格式。
- 位级编码及二进制数据存储。
- 显示压缩前后文件大小、压缩率及运行耗时。
- 支持覆盖确认、自动重命名和取消操作。

### 2.2 文件解压

- 独立读取 COD 压缩文件。
- 根据文件头频率表重建哈夫曼树。
- 无需依赖原始文本文件。
- CRC32 完整性校验。
- 字节频率一致性校验。
- 支持异常文件检测及原有文件保护。

### 2.3 编码分析

- 支持 TXT 和 COD 文件分析。
- 字节频率统计。
- 字节概率统计。
- 哈夫曼编码及码长展示。
- 信息熵计算。
- 平均编码长度计算。
- 编码效率计算。
- 加权路径长度 WPL 计算。
- 支持编码分析结果导出 CSV。

### 2.4 哈夫曼树可视化

- 自动生成哈夫曼树结构。
- 区分内部节点与叶子节点。
- 显示节点权值、符号及分支编码。
- 支持节点选择与编码路径高亮。
- 支持缩放、拖拽和适应窗口。
- 支持全屏查看。
- 支持 PNG 图片导出。

### 2.5 性能对比实验

- 支持单文件性能实验。
- 支持多规模控制变量实验。
- 支持自定义重复实验次数。
- 比较三种优先队列的建树耗时。
- 支持平均、中位数、最小及最大耗时统计。
- 支持趋势折线图及单规模柱状图。
- 支持历史实验 CSV 导入导出。
- 支持高清 PNG 图表导出。
- 支持图表全屏查看。

### 2.6 工程化功能

- 基于 QThread 的后台任务执行。
- 任务进度反馈及界面状态管理。
- 后台任务期间导航及关闭保护。
- 临时文件机制及异常处理。
- 跨页面文件路径与队列参数传递。
- 公共业务服务复用。
- 单元测试、GUI 测试及集成测试。

## 3. 技术栈

| 技术 | 用途 |
| --- | --- |
| Python | 核心算法与业务逻辑 |
| PySide6 | 图形用户界面 |
| Qt Widgets | 界面布局与组件 |
| Qt Charts | 性能实验图表 |
| QGraphicsScene | 哈夫曼树可视化 |
| QThread | 后台任务执行 |
| QtTest | GUI 自动化测试 |
| pytest | 自动化测试框架 |
| CRC32 | 文件完整性校验 |
| Git | 版本管理 |

核心压缩算法及三种优先队列均由项目自主实现。

## 4. 数据结构与算法

项目实现以下三种优先队列：

| 数据结构 | 插入 | 删除最小元素 | 哈夫曼树构建 |
| --- | --- | --- | --- |
| 二叉最小堆 | O(log n) | O(log n) | O(n log n) |
| 无序顺序表 | O(1)* | O(n) | O(n²) |
| 有序单链表 | O(n) | O(1) | O(n²) |

其中 n 表示不同字节符号的数量。

* 无序顺序表尾部追加操作按均摊时间复杂度计算。

三种优先队列采用统一的节点比较规则，
保证相同频率表能够生成一致的哈夫曼树。

哈夫曼编码的基本处理流程：

1. 读取原始文本字节。
2. 统计每个字节的出现频率。
3. 将符号节点插入优先队列。
4. 每次取出两个权值最小的节点。
5. 合并节点并重新插入优先队列。
6. 重复操作直至完成哈夫曼树构建。
7. 遍历哈夫曼树生成前缀编码。
8. 将编码转换为二进制压缩数据。

对于字节级文本压缩，不同符号数量最多为 256。

## 5. 压缩文件格式

项目使用自定义 HUF1 文件格式，
压缩文件扩展名为 `.cod`。

文件主要由以下部分组成：

- 文件标识 HUF1。
- 原始文件长度信息。
- 字节频率表。
- CRC32 校验值。
- 填充位信息。
- 哈夫曼编码二进制数据。

格式开销为：

    Metadata = 17 + 5 × n

其中 n 为不同字节符号的数量。

解压过程中根据文件内保存的频率表重新构建哈夫曼树，
从而实现独立解压。

对于空文件、单符号文件及较短文本，
系统采用对应的边界条件处理策略。

由于压缩文件需要保存元数据，
较小文件的压缩结果可能大于原始文件。

## 6. 系统架构

项目采用分层及模块化设计。

```mermaid
flowchart TD
    A[CLI 命令行] --> D[公共业务服务层]
    B[PySide6 图形界面] --> D
    C[独立性能实验脚本] --> D

    D --> E[编解码服务]
    D --> F[编码分析服务]
    D --> G[性能实验服务]
    D --> H[文件公共服务]

    E --> I[核心算法层]
    F --> I
    G --> I

    I --> J[哈夫曼编码]
    I --> K[三种优先队列]
    I --> L[位级读写]
    I --> M[COD 文件格式]
```

系统主要划分为：

- 核心算法层：负责数据结构、哈夫曼编码及二进制处理。
- 公共业务服务层：负责封装业务操作与实验逻辑。
- 交互层：负责命令行及图形用户界面。
- 测试层：负责核心算法、业务服务及 GUI 测试。

## 7. 项目目录

```text
dsj-huffman/
├── main.py
├── gui.py
├── bitio.py
├── queues.py
├── huffman.py
├── codfile.py
│
├── services/
│   ├── __init__.py
│   ├── file_service.py
│   ├── codec_service.py
│   ├── analysis_service.py
│   └── benchmark_service.py
│
├── ui/
│   ├── __init__.py
│   ├── styles.py
│   ├── main_window.py
│   ├── codec_page.py
│   ├── worker.py
│   ├── analysis_page.py
│   ├── tree_page.py
│   └── benchmark_page.py
│
├── experiments/
│   └── benchmark.py
│
├── samples/
│   ├── demo.txt
│   └── english.txt
│
├── tests/
│   ├── conftest.py
│   ├── test_bitio.py
│   ├── test_codfile.py
│   ├── test_huffman.py
│   ├── test_queues.py
│   ├── test_roundtrip.py
│   ├── test_services.py
│   ├── test_codec_service.py
│   ├── test_benchmark_service.py
│   ├── test_gui_main.py
│   ├── test_gui_codec.py
│   ├── test_gui_analysis.py
│   ├── test_gui_tree.py
│   ├── test_gui_benchmark.py
│   └── test_gui_integration.py
│
├── .gitignore
└── README.md
```

## 8. 开发与测试环境

项目当前主要开发及测试环境：

- 操作系统：Windows
- Python：3.15.3
- PySide6：6.12.1
- pytest：9.2.0
- 开发工具：PyCharm

其他 Python 及操作系统版本的兼容性尚未完整验证。

## 9. 快速开始

### 9.1 获取项目

```bash
git clone https://github.com/xhq8361/dsj-huffman.git
cd dsj-huffman
```

### 9.2 创建虚拟环境

```powershell
python -m venv .venv
```

### 9.3 安装依赖

仅运行软件：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

运行软件及自动化测试：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

项目采用独立的运行依赖与开发依赖管理方式。

- `requirements.txt`：软件运行所需的直接依赖。
- `requirements-dev.txt`：开发及自动化测试所需的直接依赖。

建议使用与项目开发环境一致的 Python 3.15.3。

### 9.4 启动图形界面

```powershell
.\.venv\Scripts\python.exe gui.py
```

软件包含六个功能页面：

1. 文件压缩
2. 文件解压
3. 编码分析
4. 哈夫曼树
5. 性能对比
6. 关于软件

## 10. 命令行使用说明

### 查看帮助

```bash
python main.py --help
```

### 文件压缩

```bash
python main.py encode samples/english.txt -o english.cod --queue heap
```

可用队列参数：

| 参数 | 数据结构 |
| --- | --- |
| heap | 二叉最小堆 |
| list | 无序顺序表 |
| linked | 有序单链表 |

### 文件解压

```bash
python main.py decode english.cod -o english_restored.txt
```

### 单文件性能实验

```bash
python main.py bench samples/english.txt --repeat 100
```

上述命令应在已激活虚拟环境的终端中运行，
也可以使用虚拟环境 Python 的完整路径执行。

## 11. 性能实验设计

为了比较三种优先队列的建树性能，
项目采用多规模控制变量实验。

| 实验变量 | 设置 |
| --- | --- |
| 符号规模 | 8、16、32、64、128、256 |
| 总频率 | 32768 |
| 随机种子 | 42 |
| 数据结构 | 3 种 |
| 正式实验重复次数 | 每种规模、每种队列 1000 次 |
| 计时方法 | perf_counter_ns |
| 统计指标 | 平均、中位数、最小、最大耗时 |

正式计时次数：

    6 × 3 × 1000 = 18000

实验通过固定随机种子、统一频率表、
建树一致性检查、预热及轮换执行顺序，
减少实验过程中无关因素造成的影响。

运行独立性能实验：

```bash
python -m experiments.benchmark
```

实验结果保存为 CSV 文件。

不同硬件、操作系统及运行环境可能产生不同的测量结果，
因此不将固定耗时作为自动化测试的通过标准。

## 12. 自动化测试

项目使用 pytest 和 PySide6.QtTest
建立自动化测试体系。

| 测试模块 | 测试数量 |
| --- | ---: |
| 位级读写 | 19 |
| 优先队列 | 27 |
| 哈夫曼编码 | 60 |
| 压缩文件格式 | 22 |
| 压缩解压往返 | 45 |
| 公共文件与分析服务 | 24 |
| 编解码服务 | 17 |
| 性能实验服务 | 27 |
| GUI 主窗口 | 10 |
| GUI 编解码 | 14 |
| GUI 编码分析 | 9 |
| GUI 哈夫曼树 | 9 |
| GUI 性能实验 | 23 |
| GUI 页面联动与集成 | 12 |
| **合计** | **318** |

运行全部测试：

```bash
python -m pytest tests/ -q
```

主分支最近一次已验证的测试结果：

```text
318 passed in 15.59s
```

测试范围包括：

- 核心数据结构及编码算法。
- 空文件与单符号等边界条件。
- 中文及英文文本无损恢复。
- 文件格式及完整性校验。
- 文件覆盖保护和异常处理。
- 公共业务服务。
- GUI 页面操作与后台任务。
- 图表数据及图片导出。
- 跨页面参数传递。
- 完整压缩、分析、建树、解压及实验流程。

测试全部通过不代表代码覆盖率为 100%。

## 13. 项目特点

- 自主实现哈夫曼编码及三种优先队列。
- 结合理论复杂度与实际性能实验。
- 支持确定性哈夫曼树构建。
- 实现自定义压缩文件格式。
- 实现完整的无损压缩与解压流程。
- 提供交互式算法可视化。
- 支持统一业务服务和模块化架构。
- 具备文件安全保护与异常处理机制。
- 建立 318 项自动化测试。
- 使用 Git 进行分支开发及版本管理。

## 14. 项目用途

本项目用于数据结构课程设计、
哈夫曼编码算法学习及优先队列性能分析。

当前主要面向 UTF-8 文本文件压缩场景，
不以替代 ZIP、7-Zip 等通用压缩工具为目标。

## 15. 项目文档

| 文档 | 内容 |
| --- | --- |
| [软件使用说明](docs/USER_GUIDE.md) | 软件安装、启动与操作说明 |
| [系统架构设计](docs/ARCHITECTURE.md) | 分层架构、核心算法、业务流程与测试设计 |
