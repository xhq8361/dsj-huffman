# 哈夫曼编码 / 译码器

数据结构课程设计 · 选题 4.5 · 计算机科学与技术（专升本）

一个纯哈夫曼的无损压缩工具：把文本文件压成 `.cod`，再从 `.cod` 还原成文本。
不加密，不调用第三方压缩库，算法全部自己实现。

---

## 1. 功能

| 动作 | 输入 | 输出 | 说明 |
| --- | --- | --- | --- |
| encode | `a.txt` | `a.cod` | 统计字符频率 → 建哈夫曼树 → 生成码表 → 位流打包 |
| decode | `a.cod` | `a.txt` | 读文件头重建树 → 按位走树 → 还原字节 |
| bench | 同一份文本 | 终端表格 | 不同优先队列实现的建树耗时对比 |

只处理文本。二进制文件不做支持，遇到非法字节序列直接报错退出。

---

## 2. 环境

- Python 3.15.3（全局解释器 `I:\python\python.exe`）
- 项目虚拟环境 `F:\dsj-huffman\.venv`，Python 3.15.3
- 第三方依赖：仅 `pytest`（测试用），运行时只用标准库
- 标准库用到：`heapq`、`collections.Counter`、`struct`、`zlib`（CRC32）、`argparse`

创建环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m ensurepip --upgrade
.\.venv\Scripts\python.exe -m pip install pytest
```

---

## 3. 用法

```powershell
# 压缩
.\.venv\Scripts\python.exe main.py encode test.txt

# 解压
.\.venv\Scripts\python.exe main.py decode test.cod

# 指定输出名
.\.venv\Scripts\python.exe main.py encode test.txt -o out.cod

# 结构对比
.\.venv\Scripts\python.exe main.py bench test.txt
```

encode 完成后在终端打印：

```
读取 28672 字节，统计 96 种字符
建树耗时 0.83 ms（heapq）
输出 16214 字节，压缩率 56.5%，平均码长 4.52 bit/字符
```

---

## 4. `.cod` 文件格式 v1

全部整数用**大端序**（big-endian）。

| 偏移 | 长度 | 字段 | 说明 |
| --- | --- | --- | --- |
| 0 | 4 | magic | 固定 `48 55 46 31`，即 ASCII `HUF1` |
| 4 | 1 | version | `0x01` |
| 5 | 1 | reserved | 保留，填 `0x00` |
| 6 | 2 | symbol_count | 不同字符的个数，1–256；空文件为 0 |
| 8 | 4 | original_length | 原始文件字节数，uint32 |
| 12 | 5×n | table | 每个字符：1 字节符号值 + 4 字节频率（uint32） |
| … | 4 | crc32 | 原始文件内容的 CRC32，uint32 |
| … | 1 | padding | 最后补了几个 0，取值 0–7 |
| … | 剩余 | bitstream | 编码后的比特流，高位在前 |

### 4.1 几条硬性约定

**符号值**：按 UTF-8 编码后的字节处理，取值范围 0–255，因此 `symbol_count` 最大 256。
不按字符（code point）处理，避免中文等多字节字符带来的歧义。

**table 的顺序**：按符号值升序排列。读写两端都不依赖顺序，但固定下来方便人工核对。

**为什么存频率而不是存码表**：译码端要用同一棵哈夫曼树，存频率就能确定性地重建。
代价是必须固定合并规则，见下条。

**合并规则（tie-break）**：建树时，权值相同时**符号值小的优先出堆**；
内部节点之间按创建序号先出。两端必须一致，否则树会长得不一样，译出来的字节全错。

**padding 的含义**：比特流末尾不足 8 位时补零凑满一字节，`padding` 记录补了几个 0。
译码时先按 `original_length` 截断，再丢掉末尾的 padding 位数。

**CRC32**：译码完成后算一遍原始内容的 CRC32，与文件头的比对，不一致就报错。
这条是防手贱，也是报告里的可靠性论证。

### 4.2 边界情况

| 情况 | 处理 |
| --- | --- |
| 空文件 | `symbol_count=0`，`original_length=0`，`padding=0`，无比特流 |
| 只有一个不同字符 | 树退化为单个叶子，该字符编码为 `0`；译码时按 `original_length` 补足 |
| 不是 .cod 或 magic 不对 | 报 `不是本程序的压缩文件`，退出码 2 |
| 版本号不认识 | 报错，不尝试兼容 |
| CRC 不匹配 | 报错，不输出解压结果 |

### 4.3 已知限制

- `original_length` 是 uint32，原文件上限 4 GB，够用；
- 不做字典匹配（LZ77），所以压缩率低于 zip，纯英文约 55%–65%；
- 空文件和单字符文件不产生实际压缩收益，属于正确性测试项。

---

## 5. 模块划分

```
dsj-huffman/
├── main.py          # 命令行入口：argparse、打印统计、串流程
├── codfile.py       # .cod 的读写：文件头、码表、CRC、padding，只管格式不管算法
├── huffman.py       # 核心：建树、生成码表、编码、译码
├── bitio.py         # 位流读写：BitWriter / BitReader
├── queues.py        # 三种优先队列实现，供 bench 对比
├── tests/           # pytest 测试
└── README.md
```

层次关系（自下而上）：

```
main.py
  ├── codfile.py ── huffman.py ── bitio.py
  │                     └─────── queues.py
  └── huffman.py
```

**接口约定**

```python
# bitio.py
class BitWriter:   write_bit(b:int) -> None; write_bits(value:int, n:int) -> None; finish() -> bytes
class BitReader:   read_bit() -> int; read_bits(n:int) -> int; remaining() -> int

# huffman.py
Node                       # freq, symbol, left, right
build_tree(freqs, queue_type="heapq") -> Node
build_codes(root) -> dict[int, str]        # 符号 -> "0110"
encode(data: bytes, codes) -> tuple[bytes, int]   # 比特流, padding
decode(stream: bytes, root, length: int, padding: int) -> bytes

# queues.py
class HeapQueue / SortedListQueue / LinkedQueue   # push(node), pop() -> node

# codfile.py
write_cod(path, freqs, crc, payload, padding) -> None
read_cod(path) -> CodFile(freqs, crc, payload, padding, original_length)
```

---

## 6. 测试计划

用 pytest，`tests/` 下按模块分层。

| 测试文件 | 覆盖内容 |
| --- | --- |
| `test_bitio.py` | 写 3 位、写非整字节长度、跨字节边界、读回一致、padding 正确 |
| `test_huffman.py` | 两字符、单字符、频率相同时的 tie-break、码表前缀性质 |
| `test_codfile.py` | 往返一致（写进去再读出来）、magic 错误、版本错误、CRC 错误 |
| `test_roundtrip.py` | 真实文本文件 encode→decode 后逐字节相等；空文件；1 字节文件 |

必测的边界：空文件、单字符文件、只有两种字符、含中文的文本、乱码式随机字节。

---

## 7. 进度

- [ ] 定格式（本文档第 4 节）
- [ ] `bitio.py` + 位流测试
- [ ] `huffman.py` 建树、码表、编码
- [ ] `codfile.py` 读写
- [ ] `main.py` 命令行跑通
- [ ] 译码与 CRC 校验
- [ ] `queues.py` 三种实现 + `bench`
- [ ] 边界测试补齐
- [ ] 报告（需求分析、概要设计、详细设计、调试分析、测试结果、使用说明）

---

## 8. 参考

- 《数据结构课程设计》教案 4.5 哈夫曼编码译码器
- Huffman, D. A. (1952). *A Method for the Construction of Minimum-Redundancy Codes*
- RFC 1951（DEFLATE），用于说明只做熵编码这半段的差距
