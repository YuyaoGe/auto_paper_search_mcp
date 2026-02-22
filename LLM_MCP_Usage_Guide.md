# Prompt-MCP工具调用指南 - 学术论文分析系统

## 工作流程概述

当用户提供论文链接、arxiv编号或标题时，按照以下步骤处理：

## 步骤1：搜索论文
```
工具：search_arxiv_papers
输入：用户提供的论文标题或关键词
输出：论文列表，包含arxiv_id、标题、作者等信息
```

## 步骤2：下载并解压论文
```
工具：download_arxiv_paper  
输入：从步骤1获得的arxiv_id
输出：下载路径和解压路径
注意：记录extracted_path用于后续操作
```

## 步骤3：查看目录结构
```
工具：list_directory_tree
输入：步骤2返回的extracted_path
输出：完整的文件树结构
目的：了解论文文件组织结构，找到.tex、.bib等文件
```

## 步骤4：收集论文基本信息

### 4.1 全局搜索关键信息
```
工具：search_keywords_globally
输入：["author", "abstract", "title", "institution", "affiliation"]
输出：包含这些关键词的文件位置和内容片段
注意：每个匹配结果会提供关键词前后30个单词的上下文
```

### 4.2 搜索GitHub链接
```
工具：search_keywords_globally
输入：["github", "repository", "code"]
输出：包含代码仓库信息的文件
注意：每个匹配结果会提供关键词前后30个单词的上下文
```

### 4.3 提取GitHub链接（如果找到）
```
工具：extract_github_links
输入：包含github关键词的文件路径
输出：GitHub链接或None
```

### 4.4 读取具体文件获取详细信息
```
工具：read_file_content
输入：从步骤4.1找到的相关文件路径
输出：文件内容，用于提取标题、作者、机构等信息
```

## 步骤5：保存论文信息
```
工具：save_paper_info
输入：
- title: 从文件中提取的论文标题
- authors: ["作者1", "作者2", "作者3"] (列表格式)
- institutions: ["机构1", "机构2"] (列表格式)  
- arxiv_id: 论文的arxiv编号
- publication_date: 论文发表时间 (如 "2024-02-15")
- github_links: 步骤4.3的结果，如果没有则传入""
输出：保存成功状态
```

## 步骤6：分析相关工作

### 6.1 搜索相关工作部分
```
工具：search_keywords_globally
输入：["related work", "related works", "literature review", "background"]
输出：包含相关工作的文件位置
注意：每个匹配结果会提供关键词前后30个单词的上下文
```

### 6.2 读取相关工作文件
```
工具：read_file_content
输入：步骤6.1找到的相关工作文件路径
输出：相关工作部分的完整内容
```

### 6.3 提取引用信息
```
工具：extract_citations_from_tex
输入：步骤6.2获得的相关工作文件内容
输出：引用键列表，如["smith2020", "jones2021"]
```

### 6.4 解析参考文献
```
工具：parse_bib_file
输入：
- bib_file_path: 从步骤3的目录结构中找到的.bib文件路径
- citation_keys: 步骤6.3返回的引用键列表
输出：匹配的引用条目完整信息
```

### 6.5 保存相关工作信息
```
工具：save_related_work
输入：
- related_work_entries: 基于步骤6.4结果的增强版本，每个条目需添加'evaluation'字段
- arxiv_id: 论文的arxiv编号
输出：保存成功状态

注意：需要为每个引用文献添加评价字段，评价内容必须摘自原文
每个条目格式：
{
    "ID": "vaswani2017attention",
    "title": "Attention is all you need", 
    "author": "Vaswani, Ashish and ...",
    "journal": "Advances in neural information processing systems",
    "year": "2017",
    "evaluation": "原文中对该文献的具体描述和评价（摘自相关工作部分）"
}
```

## 信息提取要点

### 从文件内容中提取论文信息：
1. **标题**: 查找`\title{}`或文档开头的大标题
2. **作者**: 查找`\author{}`或`\name{}`
3. **机构**: 查找`\affiliation{}`、`\institution{}`或类似标记
4. **GitHub链接**: 查找URL模式匹配github.com的链接

### 处理列表格式：
- authors和institutions必须是列表格式
- 如果原文是逗号分隔的字符串，需要拆分为列表
- 例如："John Smith, Jane Doe" → ["John Smith", "Jane Doe"]

### 全局搜索上下文：
- search_keywords_globally函数会提取关键词前后各30个单词的上下文
- 这提供了完整的句子或短语，便于理解关键词的使用场景
- 上下文信息有助于准确提取论文信息和评价引用文献

### 提取引用文献评价：
- **重要**：对引用论文的评价必须**摘自论文原文**
- 从相关工作(Related Work)部分的文本中找到对每个引用文献的具体描述和评价
- 绝对不要自己编造或推测评价内容，必须基于原文内容

## 错误处理

1. 如果搜索无结果，告知用户未找到论文
2. 如果下载失败，检查arxiv_id格式是否正确
3. 如果找不到GitHub链接，在save_paper_info中传入空字符串
4. 如果找不到相关工作，告知用户该论文可能没有详细的相关工作部分

## 最终输出格式

向用户展示：
1. 论文基本信息（标题、作者、机构、arxiv链接、GitHub链接）
2. 相关工作中的主要引用文献及其评价
3. 保存位置信息：
   - paper_info.json: 论文基本信息
   - related_work.json: 相关工作分析结果

## 注意事项

- 所有文件路径使用绝对路径或相对于工作目录的路径
- 处理编码问题，某些文件可能不是UTF-8编码
- 如果某个步骤失败，继续执行其他步骤，不要中断整个流程
- 提取的信息可能不完整，需要根据实际文件内容灵活调整搜索策略 