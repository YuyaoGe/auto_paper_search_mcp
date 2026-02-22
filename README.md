# 学术论文递归分析MCP系统

一个基于Model Context Protocol (MCP)的学术论文自动分析系统，支持自动化分析学术论文的相关工作部分，并递归地发现和分析更多相关论文。

## 🎯 使用目的

- 自动下载并解析arXiv论文源码
- 提取论文的引用信息和相关工作分析
- 发现论文中的GitHub代码链接
- 递归分析引用的相关论文
- 将分析结果结构化存储为JSON格式

## 🛠️ 安装步骤

### 1. 克隆项目
```bash
git clone <repository-url>
cd auto_paper_search_mcp
```

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

## 📚 MCP功能函数

### 🔍 搜索和获取
- `search_arxiv_papers(query)` - 根据标题搜索arxiv论文
- `download_arxiv_paper(arxiv_id)` - 下载并解压论文源码

### 📁 文件操作
- `list_tex_files(directory_path, file_extension)` - 列出指定后缀的文件
- `read_file_content(file_path)` - 读取文件内容（支持多种编码）
- `list_directory_tree(directory_path, max_depth?, show_hidden?)` - 列举目录的文件树结构，显示文件大小

### 🔍 内容分析
- `search_keywords_globally(keywords, search_directories?, file_extensions?)` - 在整个论文项目中全局搜索关键词，大小写不敏感
- `extract_citations_from_tex(tex_content)` - 提取TeX中的引用信息
- `extract_github_links(tex_content)` - 提取GitHub链接

### 📖 引用解析
- `parse_bib_file(bib_file_path, citation_keys?)` - 解析BibTeX文件，返回所有引用键
- `save_paper_info(arxiv_id, title, authors, publication_date, tex_content?)` - 保存论文完整信息到results目录
- `extract_author_affiliations(tex_content)` - 从TeX内容中提取作者单位信息

### 💾 数据存储
- `save_to_json(data, file_path, append?, arxiv_id?)` - 保存数据为JSON格式，支持自动保存到results目录

## 🎯 使用方法

### 启动MCP服务（SSE模式）

```bash
# 使用默认端口8001
python main.py

# 指定端口
python main.py --port 8080

# 允许外部连接
python main.py --host 0.0.0.0 --port 8001

# 启用调试模式
python main.py --debug
```

**访问地址：**
- 服务器地址：`http://localhost:8001`
- SSE端点：`http://localhost:8001/mcp/sse`
- 消息端点：`http://localhost:8001/mcp/messages/`

### 基本使用示例
```python
from paper_analysis_mcp import mcp_app

# 搜索论文
result = mcp_app.search_arxiv_papers("graph neural networks")

# 下载论文
download_result = mcp_app.download_arxiv_paper("2402.07140")

# 分析内容
tex_files = mcp_app.list_tex_files(download_result["extracted_path"], ".tex")
content = mcp_app.read_file_content(tex_files["files"][0])
citations = mcp_app.extract_citations_from_tex(content["content"])

# 全局搜索关键词（大小写不敏感）
keywords = ["related work", "literature review", "introduction", "methodology", "conclusion"]
search_result = mcp_app.search_keywords_globally(keywords)

# 在指定目录搜索
custom_directories = ["./downloads/2402.07140/extracted"]
search_result = mcp_app.search_keywords_globally(keywords, custom_directories)

# 查看论文目录结构
tree_result = mcp_app.list_directory_tree("./downloads/2402.07140")
print(tree_result["tree_structure"])

# 保存论文信息（自动提取作者单位和GitHub链接）
tex_content = "\\documentclass{article}...\\affiliation{MIT}...\\url{https://github.com/user/repo}..."
save_result = mcp_app.save_paper_info(
    arxiv_id="2402.07140",
    title="Graph Neural Networks: A Survey",
    authors="Smith, J., Brown, A.",
    publication_date="2024-02-15",
    tex_content=tex_content
)
print(f"arXiv URL: {save_result['arxiv_url']}")
print(f"DOI: {save_result['doi']}")
print(f"作者单位: {save_result['affiliations']}")
print(f"GitHub链接: {save_result['github_links']}")

# 解析BibTeX文件获取所有引用键
bib_result = mcp_app.parse_bib_file("./downloads/2402.07140/extracted/refs.bib")
print(f"总引用键数: {bib_result['total_count']}")
print(f"引用键列表: {bib_result['citation_keys']}")

# 指定特定引用键
specific_citations = mcp_app.parse_bib_file("./refs.bib", ["smith2020", "jones2021"])
print(f"找到的引用键: {specific_citations['citation_keys']}")
print(f"找到数量: {specific_citations['found_count']}")
```

## 📊 支持的输入格式

- arxiv链接：`https://arxiv.org/abs/2402.07140`
- arxiv编号：`2402.07140`
- 论文标题：`"Can Graph Descriptive Order Affect Solving Graph Problems with LLMs?"`

## 📁 目录结构

```
auto_paper_search_mcp/
├── main.py                  # 主启动文件（SSE模式）
├── paper_analysis_mcp.py    # MCP服务核心脚本
├── requirements.txt         # 依赖包列表
├── README.md               # 项目说明
├── downloads/              # 临时下载目录
│   └── {arxiv_id}/
│       ├── {arxiv_id}.tar.gz
│       └── extracted/      # 解压后的源码
└── results/               # 论文分析结果存储目录（按arxiv编号组织）
    └── {arxiv_id}/
        ├── paper_info.json     # 论文基本信息（包含GitHub链接）
        ├── related_work.json   # 相关工作分析
        └── citations.json      # 引用信息
```

## 🎨 输出格式

### 论文基本信息
```json
{
  "title": "Graph Neural Networks: A Survey",
  "authors": "Smith, J., Brown, A.",
  "author_affiliations": [
    "MIT Computer Science and Artificial Intelligence Laboratory",
    "Stanford University Department of Computer Science"
  ],
  "publication_date": "2024-02-15",
  "arxiv_id": "2402.07140",
  "arxiv_url": "https://arxiv.org/abs/2402.07140",
  "arxiv_pdf_url": "https://arxiv.org/pdf/2402.07140.pdf",
  "doi": "10.48550/arXiv.2402.07140",
  "github_links": [
    {
      "url": "https://github.com/user/repo",
      "context": "代码实现...",
      "type": "repository"
    }
  ],
  "processed_date": "2025-01-06T12:00:00.000Z"
}
```

### BibTeX解析结果
```json
{
  "success": true,
  "citation_keys": [
    "smith2020graph",
    "brown2021attention",
    "davis2022handbook"
  ],
  "total_count": 45
}
```

### 指定引用键过滤结果
```json
{
  "success": true,
  "citation_keys": ["smith2020graph", "brown2021attention"],
  "all_keys": ["smith2020graph", "brown2021attention", "davis2022handbook", "..."],
  "requested_keys": ["smith2020graph", "brown2021attention", "nonexistent2023"],
  "found_count": 2,
  "total_count": 45
}
```

### 相关工作分析结果
```json
{
  "paper_id": "2402.07140",
  "related_works": [
    {
      "citation_key": "smith2020",
      "title": "Some Important Work",
      "authors": "Smith et al.",
      "evaluation": "This work provides a foundation for...",
      "year": "2020"
    }
  ]
}
```

---

**注意**：本系统仅用于学术研究目的，请遵守相关网站的使用条款和版权规定。 