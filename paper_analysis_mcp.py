#!/usr/bin/env python3

import os
import json
import re
import tarfile
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse

import arxiv
import bibtexparser
from fastmcp import FastMCP

# 创建MCP实例，支持SSE
mcp_app = FastMCP(
    "Paper Analysis MCP", 
    sse_path="/mcp/sse", 
    message_path="/mcp/messages/",
    init_timeout=30.0,  # 增加初始化超时时间
    connection_timeout=60.0  # 增加连接超时时间
)

# 配置常量
DOWNLOAD_DIR = "./downloads"
RESULTS_DIR = "./results"
MAX_SEARCH_RESULTS = 20
DEFAULT_DELAY_SECONDS = 3.0


def ensure_directories():
    """确保必要的目录存在"""
    Path(DOWNLOAD_DIR).mkdir(exist_ok=True)
    Path(RESULTS_DIR).mkdir(exist_ok=True)


def remove_tex_comments(tex_content: str) -> str:
    """
    移除TeX文件中的注释内容（%和%%开头的行）
    
    Args:
        tex_content: TeX文件内容
        
    Returns:
        移除注释后的内容
    """
    if not tex_content:
        return tex_content
    
    lines = tex_content.split('\n')
    filtered_lines = []
    
    for line in lines:
        # 移除以%或%%开头的注释行（考虑前导空白字符）
        stripped_line = line.strip()
        if not stripped_line.startswith('%'):
            # 移除行内注释（不在字符串中的%）
            # 简单处理：找到不在{}内的%
            in_braces = 0
            clean_line = ""
            i = 0
            while i < len(line):
                char = line[i]
                if char == '{':
                    in_braces += 1
                elif char == '}':
                    in_braces = max(0, in_braces - 1)
                elif char == '%' and in_braces == 0:
                    # 检查是否是转义的%
                    if i > 0 and line[i-1] == '\\':
                        clean_line += char
                    else:
                        # 这是注释开始，停止处理这一行
                        break
                else:
                    clean_line += char
                i += 1
            filtered_lines.append(clean_line.rstrip())
        
    return '\n'.join(filtered_lines)


def extract_arxiv_id(input_str: str) -> Optional[str]:
    """从输入字符串中提取arxiv ID"""
    if not input_str:
        return None
    
    # 如果是完整的arxiv URL
    if "arxiv.org" in input_str:
        match = re.search(r"arxiv\.org/abs/(\d+\.\d+(?:v\d+)?)", input_str)
        if match:
            return match.group(1)
    
    # 如果是直接的arxiv ID
    if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", input_str):
        return input_str
    
    return None


@mcp_app.tool()
def extract_author_info_from_tex(tex_file_path: str) -> Dict[str, Any]:
    """
    从TeX文件中直接提取\\begin{abstract}和\\begin{document}之间的原始内容
    
    🔍 工作原理：
    通过字符串匹配找到\\begin{abstract}和\\begin{document}标记，
    直接返回相关范围的原始内容，不进行自动解析。
    
    📍 内容提取范围：
    - 如果找到两个标记：返回\\begin{abstract}和\\begin{document}之间的完整内容
    - 如果只找到\\begin{abstract}：返回\\begin{abstract}之后的所有内容
    - 如果只找到\\begin{document}：返回\\begin{document}之前的所有内容
    - 如果都没找到：返回整个文件内容
    
    ⚠️ 重要说明：
    此函数直接返回原始TeX内容，不进行自动解析。
    用户需要手动查看raw_content字段中的内容来提取作者和机构信息。
    
    Args:
        tex_file_path: TeX文件路径
        
    Returns:
        包含原始内容的字典，格式如下：
        {
            "success": True/False,
            "raw_content": "提取的原始TeX内容",
            "extraction_range": "说明提取的内容范围",
            "note": "说明信息",
            "error_message": "错误信息"
        }
        
    💡 使用建议：
    1. 查看 raw_content 获取原始内容
    2. 查看 extraction_range 了解提取范围
    3. 手动识别作者和机构信息
    4. 使用 save_paper_info() 保存信息
    """
    try:
        # 读取文件内容
        file_result = read_file_content(tex_file_path)
        if not file_result["success"]:
            return {
                "success": False,
                "authors": [],
                "institutions": [],
                "title": "",
                "raw_content": "",
                "error_message": file_result["error_message"]
            }
        
        tex_content = file_result["content"]
        
        # 移除注释
        clean_content = remove_tex_comments(tex_content)
        
        # 查找\begin{abstract}和\begin{document}之间的内容
        abstract_start = clean_content.find("\\begin{abstract}")
        document_start = clean_content.find("\\begin{document}")
        
        if abstract_start != -1 and document_start != -1:
            # 找到了两个标记，返回它们之间的内容
            header_content = clean_content[abstract_start:document_start]
            extraction_range = f"\\begin{{abstract}}和\\begin{{document}}之间的内容（共{len(header_content)}字符）"
        elif abstract_start != -1:
            # 只找到abstract，返回abstract之后的内容
            header_content = clean_content[abstract_start:]
            extraction_range = f"\\begin{{abstract}}之后的所有内容（共{len(header_content)}字符）"
        elif document_start != -1:
            # 只找到document，返回document之前的内容
            header_content = clean_content[:document_start]
            extraction_range = f"\\begin{{document}}之前的所有内容（共{len(header_content)}字符）"
        else:
            # 都没找到，返回整个文件内容
            header_content = clean_content
            extraction_range = f"整个文件内容（未找到标记，共{len(header_content)}字符）"
        
        # 直接返回原始内容，不进行解析
        return {
            "success": True,
            "raw_content": header_content,
            "extraction_range": extraction_range,
            "note": "返回原始内容，请手动查看raw_content字段中的内容。",
            "error_message": ""
        }
        

        
    except Exception as e:
        return {
            "success": False,
            "raw_content": "",
            "extraction_range": "处理失败",
            "note": "处理文件时发生错误",
            "error_message": str(e)
        }


@mcp_app.tool()
def search_arxiv_papers(query: str, search_type: str = "auto") -> Dict[str, Any]:
    """
    根据论文标题或关键词搜索arxiv，支持多种搜索策略以提高准确性
    
    Args:
        query: 论文标题或关键词
        search_type: 搜索类型，可选值：
            - "auto": 自动判断并使用最佳搜索策略（默认）
            - "title": 在标题字段中精确搜索
            - "title_fuzzy": 在标题字段中模糊搜索
            - "all": 在所有字段中搜索
            - "author": 在作者字段中搜索
            - "abstract": 在摘要字段中搜索
        
    Returns:
        包含搜索结果的字典，包含papers列表和搜索策略信息
    """
    try:
        ensure_directories()
        
        # 创建arxiv客户端
        client = arxiv.Client(delay_seconds=DEFAULT_DELAY_SECONDS)
        
        # 根据搜索类型构建查询字符串
        search_queries = []
        strategies_used = []
        
        if search_type == "auto":
            # 自动模式：尝试多种搜索策略
            # 1. 首先尝试标题字段精确匹配
            title_exact = f'ti:"{query}"'
            search_queries.append(title_exact)
            strategies_used.append("title_exact")
            
            # 2. 如果查询包含多个词，尝试标题字段中的AND搜索
            if len(query.split()) > 1:
                title_and = "ti:" + " AND ti:".join(f'"{word}"' for word in query.split())
                search_queries.append(title_and)
                strategies_used.append("title_and")
            
            # 3. 标题字段模糊匹配
            title_fuzzy = f"ti:{query}"
            search_queries.append(title_fuzzy)
            strategies_used.append("title_fuzzy")
            
            # 4. 最后尝试全文搜索
            search_queries.append(query)
            strategies_used.append("all_fields")
            
        elif search_type == "title":
            # 标题精确搜索
            search_queries.append(f'ti:"{query}"')
            strategies_used.append("title_exact")
            
        elif search_type == "title_fuzzy":
            # 标题模糊搜索
            search_queries.append(f"ti:{query}")
            strategies_used.append("title_fuzzy")
            
        elif search_type == "author":
            # 作者搜索
            search_queries.append(f"au:{query}")
            strategies_used.append("author")
            
        elif search_type == "abstract":
            # 摘要搜索
            search_queries.append(f"abs:{query}")
            strategies_used.append("abstract")
            
        else:  # search_type == "all"
            # 全字段搜索
            search_queries.append(query)
            strategies_used.append("all_fields")
        
        all_papers = []
        search_results = []
        
        # 执行搜索策略
        for i, search_query in enumerate(search_queries):
            try:
                search = arxiv.Search(
                    query=search_query,
                    max_results=MAX_SEARCH_RESULTS,
                    sort_by=arxiv.SortCriterion.Relevance
                )
                
                papers = []
                for result in client.results(search):
                    paper_info = {
                        "title": result.title,
                        "arxiv_id": result.entry_id.split("/")[-1],
                        "authors": ", ".join([author.name for author in result.authors]),
                        "published_date": result.published.strftime("%Y-%m-%d"),
                        "summary": result.summary[:200] + "..." if len(result.summary) > 200 else result.summary,
                        "primary_category": result.primary_category,
                        "categories": result.categories,
                        "pdf_url": result.pdf_url,
                        "search_strategy": strategies_used[i]
                    }
                    papers.append(paper_info)
                
                search_results.append({
                    "strategy": strategies_used[i],
                    "query_used": search_query,
                    "results_count": len(papers),
                    "papers": papers
                })
                
                # 如果是auto模式且找到了结果，可以提前停止
                if search_type == "auto" and len(papers) > 0:
                    # 对于auto模式，使用第一个有结果的策略
                    all_papers = papers
                    break
                elif search_type != "auto":
                    # 对于指定策略模式，直接使用结果
                    all_papers = papers
                    break
                    
            except Exception as strategy_error:
                search_results.append({
                    "strategy": strategies_used[i],
                    "query_used": search_query,
                    "results_count": 0,
                    "papers": [],
                    "error": str(strategy_error)
                })
        
        # 如果auto模式下没有找到结果，使用最后一个策略的结果
        if search_type == "auto" and len(all_papers) == 0 and search_results:
            all_papers = search_results[-1]["papers"]
        
        # 去重（基于arxiv_id）
        seen_ids = set()
        unique_papers = []
        for paper in all_papers:
            if paper["arxiv_id"] not in seen_ids:
                unique_papers.append(paper)
                seen_ids.add(paper["arxiv_id"])
        
        return {
            "success": True,
            "papers": unique_papers,
            "count": len(unique_papers),
            "search_type": search_type,
            "original_query": query,
            "search_strategies_used": strategies_used,
            "detailed_results": search_results,
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "error_message": str(e),
            "papers": [],
            "count": 0,
            "search_type": search_type,
            "original_query": query,
            "search_strategies_used": [],
            "detailed_results": []
        }


@mcp_app.tool()
def download_arxiv_paper(arxiv_id: str) -> Dict[str, Any]:
    """
    下载并解压arxiv论文源码
    
    Args:
        arxiv_id: arxiv ID (如 "2402.07140")
        
    Returns:
        包含下载和解压状态的字典
    """
    try:
        ensure_directories()
        
        # 清理和验证arxiv ID
        clean_id = extract_arxiv_id(arxiv_id)
        if not clean_id:
            return {
                "success": False,
                "error_message": f"Invalid arxiv ID format: {arxiv_id}",
                "download_path": "",
                "extraction_success": False,
                "extracted_path": "",
                "published_date": ""
            }
        
        # 创建arxiv客户端
        client = arxiv.Client(delay_seconds=DEFAULT_DELAY_SECONDS)
        
        # 搜索论文
        search = arxiv.Search(id_list=[clean_id])
        paper = next(client.results(search), None)
        
        if not paper:
            return {
                "success": False,
                "error_message": f"Paper not found: {clean_id}",
                "download_path": "",
                "extraction_success": False,
                "extracted_path": "",
                "published_date": ""
            }
        
        # 创建results目录下的arxiv编号目录
        paper_dir = os.path.join(RESULTS_DIR, clean_id)
        Path(paper_dir).mkdir(exist_ok=True)
        
        # 同时保留downloads目录兼容性
        download_path = os.path.join(DOWNLOAD_DIR, clean_id)
        Path(download_path).mkdir(exist_ok=True)
        
        source_file = os.path.join(download_path, f"{clean_id}.tar.gz")
        paper.download_source(filename=source_file)
        
        # 解压源码
        extracted_path = os.path.join(download_path, "extracted")
        Path(extracted_path).mkdir(exist_ok=True)
        
        extraction_success = False
        try:
            with tarfile.open(source_file, "r:gz") as tar:
                tar.extractall(path=extracted_path)
            extraction_success = True
        except Exception as extract_error:
            return {
                "success": True,
                "download_path": source_file,
                "extraction_success": False,
                "extracted_path": "",
                "published_date": paper.published.strftime("%Y-%m-%d"),
                "error_message": f"Extraction failed: {str(extract_error)}"
            }
        
        return {
            "success": True,
            "download_path": source_file,
            "extraction_success": extraction_success,
            "extracted_path": extracted_path,
            "published_date": paper.published.strftime("%Y-%m-%d"),
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "error_message": str(e),
            "download_path": "",
            "extraction_success": False,
            "extracted_path": "",
            "published_date": ""
        }

@mcp_app.tool()
def list_tex_files(directory_path: str, file_extension: str = ".tex") -> Dict[str, Any]:
    """
    列出指定路径下的特定后缀文件
    
    Args:
        directory_path: 目录路径
        file_extension: 文件扩展名 (如 ".tex", ".bib", ".txt")
        
    Returns:
        包含文件列表的字典
    """
    try:
        if not os.path.exists(directory_path):
            return {
                "success": False,
                "files": [],
                "count": 0,
                "error_message": f"Directory not found: {directory_path}"
            }
        
        files = []
        for root, dirs, filenames in os.walk(directory_path):
            for filename in filenames:
                if filename.lower().endswith(file_extension.lower()):
                    files.append(os.path.join(root, filename))
        
        return {
            "success": True,
            "files": files,
            "count": len(files),
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "files": [],
            "count": 0,
            "error_message": str(e)
        }


@mcp_app.tool()
def read_file_content(file_path: str, remove_comments: bool = True) -> Dict[str, Any]:
    """
    读取文件内容，对于TeX文件自动移除注释
    
    Args:
        file_path: 文件路径
        remove_comments: 是否移除TeX注释（默认True，仅对.tex文件生效）
        
    Returns:
        包含文件内容的字典，TeX文件会自动移除%开头的注释
    """
    try:
        if not os.path.exists(file_path):
            return {
                "success": False,
                "content": "",
                "error_message": f"File not found: {file_path}"
            }
        
        # 尝试多种编码
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()
                
                # 对于TeX文件，自动移除注释
                is_tex_file = file_path.lower().endswith('.tex')
                if is_tex_file and remove_comments:
                    content = remove_tex_comments(content)
                
                return {
                    "success": True,
                    "content": content,
                    "error_message": "",
                    "encoding_used": encoding,
                    "comments_removed": is_tex_file and remove_comments
                }
            except UnicodeDecodeError:
                continue
        
        return {
            "success": False,
            "content": "",
            "error_message": f"Could not decode file with any supported encoding: {file_path}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "content": "",
            "error_message": str(e)
        }


@mcp_app.tool()
def search_keywords_globally(keywords: List[str], search_directories: List[str] = None, file_extensions: List[str] = None) -> Dict[str, Any]:
    """
    在整个论文项目中全局搜索关键词列表，大小写不敏感
    
    🔍 搜索建议：
    - 可以使用多个相似的关键词提高搜索覆盖率
    - 例如：["related work", "literature review", "background", "prior work"] 
    - 例如：["methodology", "methods", "approach", "technique"]
    - 例如：["conclusion", "conclusions", "summary", "discussion"]
    
    📝 返回信息：
    - 精简的搜索结果，只包含最重要的匹配信息
    - 每个匹配文件只显示匹配的关键词列表和最佳上下文片段
    
    Args:
        keywords: 关键词列表，支持多个相似关键词以提高搜索准确性
                 (如 ["related work", "literature review", "prior work"])
        search_directories: 可选，指定搜索目录列表 (默认搜索下载和结果目录)
        file_extensions: 可选，指定文件扩展名列表 (默认: [".tex", ".txt", ".md"])
        
    Returns:
        精简的搜索结果字典，包含：
        - matched_files: 匹配文件列表（只含关键词和最佳上下文）
        - total_files_matched: 匹配文件数量
        - keywords_searched: 搜索的关键词
        - summary: 搜索结果摘要
    """
    try:
        # 设置默认搜索目录
        if search_directories is None:
            search_directories = [DOWNLOAD_DIR, RESULTS_DIR]
        
        # 设置默认文件扩展名
        if file_extensions is None:
            file_extensions = [".tex", ".txt", ".md", ".bib"]
        
        # 确保搜索目录存在
        ensure_directories()
        
        # 收集所有要搜索的文件
        all_files = []
        for directory in search_directories:
            if os.path.exists(directory):
                for ext in file_extensions:
                    files_result = list_tex_files(directory, ext)
                    if files_result["success"]:
                        all_files.extend(files_result["files"])
        
        # 去重
        all_files = list(set(all_files))
        
        matched_files = []
        total_files_checked = 0
        
        for file_path in all_files:
            if not os.path.exists(file_path):
                continue
                
            total_files_checked += 1
            
            # 读取文件内容（TeX文件会自动移除注释）
            file_result = read_file_content(file_path, remove_comments=True)
            if not file_result["success"]:
                continue
            
            content = file_result["content"].lower()
            file_matched_keywords = []
            keyword_positions = []
            
            # 检查每个关键词
            for keyword in keywords:
                keyword_lower = keyword.lower()
                
                # 搜索关键词的多种可能格式
                search_patterns = [
                    # 完整匹配
                    rf"\b{re.escape(keyword_lower)}\b",
                    # TeX章节格式
                    rf"\\(?:sub)*section\*?\{{[^}}]*{re.escape(keyword_lower)}[^}}]*\}}",
                    # 替换空格的变体
                    rf"\b{re.escape(keyword_lower.replace(' ', ''))}\b",
                    rf"\b{re.escape(keyword_lower.replace(' ', '-'))}\b",
                    rf"\b{re.escape(keyword_lower.replace(' ', '_'))}\b",
                    # 灵活匹配（单词间可以有其他字符）
                    rf"{keyword_lower.replace(' ', '.*')}",
                ]
                
                found_in_file = False
                best_confidence = 0.0
                best_context = ""
                
                for i, pattern in enumerate(search_patterns):
                    matches = re.finditer(pattern, content, re.IGNORECASE | re.DOTALL)
                    
                    for match in matches:
                        if not found_in_file:
                            found_in_file = True
                            
                            # 计算置信度（精确匹配得分更高）
                            confidence = 1.0 - (i * 0.1)  # 第一个模式得分最高
                            
                            if confidence > best_confidence:
                                best_confidence = confidence
                                
                                                            # 提取上下文（前后30个单词）
                            # 向前查找30个单词
                            start_pos = match.start()
                            word_count = 0
                            while start_pos > 0 and word_count < 30:
                                start_pos -= 1
                                if content[start_pos].isspace() and start_pos + 1 < len(content) and not content[start_pos + 1].isspace():
                                    word_count += 1
                            start_pos = max(0, start_pos)
                            
                            # 向后查找30个单词
                            end_pos = match.end()
                            word_count = 0
                            while end_pos < len(content) and word_count < 30:
                                if content[end_pos].isspace() and end_pos + 1 < len(content) and not content[end_pos + 1].isspace():
                                    word_count += 1
                                end_pos += 1
                            end_pos = min(len(content), end_pos)
                            
                            best_context = content[start_pos:end_pos]
                            
                            # 记录位置信息
                            keyword_positions.append({
                                "keyword": keyword,
                                "position": match.start(),
                                "matched_text": match.group(),
                                "confidence": confidence,
                                "context": best_context  # 已经是30个单词的上下文
                            })
                
                if found_in_file:
                    file_matched_keywords.append({
                        "keyword": keyword,
                        "confidence": best_confidence,
                        "context": best_context
                    })
            
            # 如果文件中找到了任何关键词，添加到结果中
            if file_matched_keywords:
                # 精简匹配的关键词信息，只保留关键词名称和最佳上下文
                simplified_keywords = []
                best_context = ""
                for kw in file_matched_keywords:
                    simplified_keywords.append(kw["keyword"])
                    if kw["confidence"] > 0.7 and len(kw["context"]) > len(best_context):
                        best_context = kw["context"][:150] + "..." if len(kw["context"]) > 150 else kw["context"]
                
                matched_files.append({
                    "file_path": file_path,
                    "file_name": os.path.basename(file_path),
                    "matched_keywords": simplified_keywords,
                    "best_context": best_context,
                    "total_matches": len(file_matched_keywords)
                })
        
        # 按匹配数量排序
        matched_files.sort(key=lambda x: x["total_matches"], reverse=True)
        
        return {
            "success": True,
            "matched_files": matched_files,
            "total_files_matched": len(matched_files),
            "keywords_searched": keywords,
            "summary": f"在{len(all_files)}个文件中找到{len(matched_files)}个匹配文件",
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "matched_files": [],
            "total_files_matched": 0,
            "keywords_searched": keywords if keywords else [],
            "summary": "搜索失败",
            "error_message": str(e)
        }


@mcp_app.tool()
def parse_bib_file(bib_file_path: str, citation_keys: List[str] = None) -> Dict[str, Any]:
    """
    解析bib文件中的引用信息，返回指定citation_keys对应的完整引用条目
    
    Args:
        bib_file_path: bib文件路径
        citation_keys: 学术论文在tex中的引用键列表 (如 ["vaswani2017attention", "smith2020"])
                      如果为None，返回所有引用条目
        
    Returns:
        包含匹配引用条目的字典
    """
    try:
        file_result = read_file_content(bib_file_path)
        if not file_result["success"]:
            return {
                "success": False,
                "entries": [],
                "error_message": file_result["error_message"]
            }
        
        # 解析bib文件
        bib_content = file_result["content"]
        
        try:
            bib_database = bibtexparser.loads(bib_content)
        except Exception as parse_error:
            return {
                "success": False,
                "entries": [],
                "error_message": f"BibTeX parsing error: {str(parse_error)}"
            }
        
        # 如果指定了特定的引用键，进行过滤
        if citation_keys is not None:
            requested_keys = set(citation_keys)
            found_entries = []
            found_keys = []
            
            for entry in bib_database.entries:
                entry_id = entry.get('ID', '')
                if entry_id in requested_keys:
                    found_entries.append(entry)
                    found_keys.append(entry_id)
            
            return {
                "success": True,
                "entries": found_entries,
                "found_keys": found_keys,
                "requested_keys": citation_keys,
                "found_count": len(found_entries),
                "total_available": len(bib_database.entries),
                "error_message": ""
            }
        else:
            # 返回所有引用条目
            all_keys = [entry.get('ID', '') for entry in bib_database.entries]
            return {
                "success": True,
                "entries": bib_database.entries,
                "found_keys": all_keys,
                "found_count": len(bib_database.entries),
                "total_available": len(bib_database.entries),
                "error_message": ""
            }
        
    except Exception as e:
        return {
            "success": False,
            "entries": [],
            "error_message": str(e)
        }



@mcp_app.tool()
def extract_citations_from_tex(tex_content: str) -> Dict[str, Any]:
    """
    从TeX内容中提取引用信息
    
    Args:
        tex_content: TeX文件内容
        
    Returns:
        包含引用信息的字典
    """
    try:
        # 查找所有 \cite{} 引用
        cite_patterns = [
            r"\\cite\{([^}]+)\}",
            r"\\citep\{([^}]+)\}",
            r"\\citet\{([^}]+)\}",
            r"\\citeauthor\{([^}]+)\}",
            r"\\citeyear\{([^}]+)\}",
            r"\\citealt\{([^}]+)\}",
            r"\\citepalias\{([^}]+)\}"
        ]
        
        all_citations = set()
        
        for pattern in cite_patterns:
            matches = re.findall(pattern, tex_content, re.IGNORECASE)
            for match in matches:
                # 处理多个引用，如 \cite{ref1,ref2,ref3}
                citations = [cite.strip() for cite in match.split(',')]
                all_citations.update(citations)
        
        return {
            "success": True,
            "citations": list(all_citations),
            "count": len(all_citations),
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "citations": [],
            "count": 0,
            "error_message": str(e)
        }


@mcp_app.tool()
def list_directory_tree(directory_path: str, max_depth: int = 5, show_hidden: bool = False) -> Dict[str, Any]:
    """
    列举目录下的文件树结构
    
    Args:
        directory_path: 目录路径
        max_depth: 最大深度 (默认: 5)
        show_hidden: 是否显示隐藏文件 (默认: False)
        
    Returns:
        包含文件树结构的字典
    """
    try:
        if not os.path.exists(directory_path):
            return {
                "success": False,
                "tree_structure": "",
                "file_count": 0,
                "directory_count": 0,
                "error_message": f"Directory not found: {directory_path}"
            }
        
        if not os.path.isdir(directory_path):
            return {
                "success": False,
                "tree_structure": "",
                "file_count": 0,
                "directory_count": 0,
                "error_message": f"Path is not a directory: {directory_path}"
            }
        
        # 生成文件树
        tree_lines = []
        file_count = 0
        directory_count = 0
        
        def generate_tree(path: str, prefix: str = "", depth: int = 0):
            nonlocal file_count, directory_count
            
            if depth > max_depth:
                return
            
            try:
                # 获取目录内容
                items = []
                for item in os.listdir(path):
                    if not show_hidden and item.startswith('.'):
                        continue
                    items.append(item)
                
                # 排序：目录在前，文件在后
                items.sort(key=lambda x: (os.path.isfile(os.path.join(path, x)), x.lower()))
                
                for i, item in enumerate(items):
                    item_path = os.path.join(path, item)
                    is_last = i == len(items) - 1
                    
                    # 选择合适的前缀符号
                    if is_last:
                        current_prefix = "└── "
                        next_prefix = prefix + "    "
                    else:
                        current_prefix = "├── "
                        next_prefix = prefix + "│   "
                    
                    # 添加到树结构
                    if os.path.isdir(item_path):
                        tree_lines.append(f"{prefix}{current_prefix}{item}/")
                        directory_count += 1
                        # 递归处理子目录
                        generate_tree(item_path, next_prefix, depth + 1)
                    else:
                        # 获取文件大小
                        try:
                            size = os.path.getsize(item_path)
                            if size > 1024 * 1024:
                                size_str = f" ({size / (1024 * 1024):.1f}MB)"
                            elif size > 1024:
                                size_str = f" ({size / 1024:.1f}KB)"
                            else:
                                size_str = f" ({size}B)"
                        except:
                            size_str = ""
                        
                        tree_lines.append(f"{prefix}{current_prefix}{item}{size_str}")
                        file_count += 1
                        
            except PermissionError:
                tree_lines.append(f"{prefix}├── [Permission Denied]")
            except Exception as e:
                tree_lines.append(f"{prefix}├── [Error: {str(e)}]")
        
        # 添加根目录
        root_name = os.path.basename(directory_path) or directory_path
        tree_lines.append(f"{root_name}/")
        directory_count += 1
        
        # 生成树结构
        generate_tree(directory_path)
        
        tree_structure = "\n".join(tree_lines)
        
        # 生成统计信息
        stats = {
            "total_files": file_count,
            "total_directories": directory_count - 1,  # 减去根目录
            "max_depth_reached": max_depth,
            "hidden_files_shown": show_hidden
        }
        
        return {
            "success": True,
            "tree_structure": tree_structure,
            "file_count": file_count,
            "directory_count": directory_count - 1,
            "stats": stats,
            "directory_path": directory_path,
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "tree_structure": "",
            "file_count": 0,
            "directory_count": 0,
            "error_message": str(e)
        }


@mcp_app.tool()
def extract_github_links(file_path: str) -> Optional[str]:
    """
    从论文文件中提取GitHub链接
    
    Args:
        file_path: 包含论文内容的文件路径
        
    Returns:
        GitHub链接（如果找到），否则返回None
    """
    try:
        # 检查文件是否存在
        if not os.path.exists(file_path):
            return None
        
        # 读取文件内容
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            # 如果UTF-8解码失败，尝试其他编码
            try:
                with open(file_path, 'r', encoding='latin-1') as f:
                    content = f.read()
            except:
                return None
        
        # GitHub链接的多种模式
        github_patterns = [
            r"https?://github\.com/[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",
            r"github\.com/[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",
            r"\\url\{[^}]*github\.com[^}]*\}",
            r"\\href\{[^}]*github\.com[^}]*\}",
        ]
        
        github_links = set()
        
        for pattern in github_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                # 清理链接
                link = match.replace("\\url{", "").replace("\\href{", "").replace("}", "")
                if not link.startswith("http"):
                    link = "https://" + link
                github_links.add(link)
        
        # 返回第一个找到的GitHub链接，如果没有则返回None
        if github_links:
            return list(github_links)[0]
        else:
            return None
        
    except Exception as e:
        return None


@mcp_app.tool()
def save_related_work(related_work_entries: List[Dict[str, Any]], arxiv_id: str) -> Dict[str, Any]:
    """
    保存相关工作(Related Work)信息到downloads目录
    
    Args:
        related_work_entries: 相关工作条目列表，每个条目包含：
            - 从parse_bib_file返回的原始引用信息字典 (ID, title, author, journal, year等)
            - 新增字段 'evaluation': 在当前论文中对这个被引用论文的评价/描述
            
            示例格式：
            [
                {
                    "ID": "vaswani2017attention",
                    "title": "Attention is all you need",
                    "author": "Vaswani, Ashish and Shazeer, Noam and ...",
                    "journal": "Advances in neural information processing systems",
                    "year": "2017",
                    "evaluation": "提出了Transformer架构，彻底改变了NLP领域"
                },
                {
                    "ID": "smith2020example",
                    "title": "Example Paper Title",
                    "author": "Smith, John and ...",
                    "journal": "Example Journal",
                    "year": "2020",
                    "evaluation": "在某某方面做出了重要贡献，但存在一些局限性"
                }
            ]
        
        arxiv_id: arxiv论文ID (如 2402.07140)，用于确定保存路径
        
    Returns:
        保存结果的字典，包含：
        - success: 是否保存成功
        - file_path: 保存的文件路径
        - entries_count: 保存的条目数量
        - target_directory: 目标目录路径
        - error_message: 错误信息（如果有）
        
    注意：
        1. 此函数将related_work_entries列表保存为JSON格式
        2. 保存路径为downloads目录下的arxiv编号目录，文件名为related_work.json
        3. 与paper_info.json在同一目录下
        4. 每个条目必须包含'evaluation'字段，用于存储对该引用文献的评价
        5. 如果目标目录不存在，会自动创建
    """
    try:
        ensure_directories()
        
        # 处理arxiv ID - 查找现有目录
        base_arxiv_id = arxiv_id.split('v')[0]  # 移除版本号
        
        # 在downloads目录中查找匹配的目录
        target_dir = None
        if os.path.exists(DOWNLOAD_DIR):
            for item in os.listdir(DOWNLOAD_DIR):
                item_path = os.path.join(DOWNLOAD_DIR, item)
                if os.path.isdir(item_path):
                    # 检查是否匹配arxiv ID（带或不带版本号）
                    if item.startswith(base_arxiv_id):
                        target_dir = item_path
                        break
        
        # 如果没有找到现有目录，创建新目录
        if target_dir is None:
            # 如果原始arxiv_id包含版本号，使用原始格式，否则默认v5
            if 'v' in arxiv_id:
                dir_name = arxiv_id
            else:
                dir_name = f"{arxiv_id}v5"
            target_dir = os.path.join(DOWNLOAD_DIR, dir_name)
            Path(target_dir).mkdir(parents=True, exist_ok=True)
        
        # 验证输入数据格式
        if not isinstance(related_work_entries, list):
            return {
                "success": False,
                "file_path": "",
                "entries_count": 0,
                "target_directory": target_dir,
                "error_message": "related_work_entries必须是列表格式"
            }
        
        # 验证每个条目是否包含必要字段
        for i, entry in enumerate(related_work_entries):
            if not isinstance(entry, dict):
                return {
                    "success": False,
                    "file_path": "",
                    "entries_count": 0,
                    "target_directory": target_dir,
                    "error_message": f"条目{i}必须是字典格式"
                }
            
            if 'evaluation' not in entry:
                return {
                    "success": False,
                    "file_path": "",
                    "entries_count": 0,
                    "target_directory": target_dir,
                    "error_message": f"条目{i}缺少'evaluation'字段"
                }
        
        # 准备保存的数据
        save_data = {
            "arxiv_id": base_arxiv_id,
            "related_work_entries": related_work_entries,
            "entries_count": len(related_work_entries),
            "processed_date": datetime.now().isoformat(),
            "description": "相关工作分析结果，包含引用文献的详细信息和评价"
        }
        
        # 保存JSON文件
        json_file_path = os.path.join(target_dir, "related_work.json")
        with open(json_file_path, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, indent=2, ensure_ascii=False)
        
        return {
            "success": True,
            "file_path": json_file_path,
            "entries_count": len(related_work_entries),
            "target_directory": target_dir,
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "file_path": "",
            "entries_count": 0,
            "target_directory": "",
            "error_message": str(e)
        }


@mcp_app.tool()
def save_paper_info(title: str, authors: List[str], institutions: List[str], arxiv_id: str, publication_date: str, github_links: str = "", evaluation: str = None) -> Dict[str, Any]:
    """
    保存论文信息到downloads目录
    
    Args:
        title: 论文标题
        authors: 论文作者列表
        institutions: 作者机构列表
        arxiv_id: arxiv论文ID (如 2402.07140)
        publication_date: 论文发表时间 (如 "2024-02-15")
        github_links: GitHub链接（可选，如果没有则输入""）
        evaluation: 用户对此论文的评价（可选，如果没有则设置为None）
        
    Returns:
        保存结果的字典
    """
    try:
        ensure_directories()
        
        # 处理arxiv ID - 查找现有目录
        base_arxiv_id = arxiv_id.split('v')[0]  # 移除版本号
        
        # 在downloads目录中查找匹配的目录
        target_dir = None
        if os.path.exists(DOWNLOAD_DIR):
            for item in os.listdir(DOWNLOAD_DIR):
                item_path = os.path.join(DOWNLOAD_DIR, item)
                if os.path.isdir(item_path):
                    # 检查是否匹配arxiv ID（带或不带版本号）
                    if item.startswith(base_arxiv_id):
                        target_dir = item_path
                        break
        
        # 如果没有找到现有目录，创建新目录
        if target_dir is None:
            # 如果原始arxiv_id包含版本号，使用原始格式，否则默认v5
            if 'v' in arxiv_id:
                dir_name = arxiv_id
            else:
                dir_name = f"{arxiv_id}v5"
            target_dir = os.path.join(DOWNLOAD_DIR, dir_name)
            Path(target_dir).mkdir(parents=True, exist_ok=True)
        
        # 准备保存的数据
        paper_data = {
            "title": title,
            "authors": authors,
            "institutions": institutions,
            "arxiv_id": base_arxiv_id,
            "arxiv_url": f"https://arxiv.org/abs/{base_arxiv_id}",
            "doi": f"https://doi.org/10.48550/arXiv.{base_arxiv_id}",
            "publication_date": publication_date,
            "github_links": github_links if github_links else "",
            "evaluation": evaluation,
            "saved_date": datetime.now().isoformat()
        }
        
        # 保存JSON文件
        json_file_path = os.path.join(target_dir, "paper_info.json")
        with open(json_file_path, 'w', encoding='utf-8') as f:
            json.dump(paper_data, f, indent=2, ensure_ascii=False)
        
        return {
            "success": True,
            "file_path": json_file_path,
            "target_directory": target_dir,
            "arxiv_url": paper_data["arxiv_url"],
            "doi": paper_data["doi"],
            "error_message": ""
        }
        
    except Exception as e:
        return {
            "success": False,
            "file_path": "",
            "target_directory": "",
            "arxiv_url": "",
            "doi": "",
            "error_message": str(e)
        }


if __name__ == "__main__":
    # 运行MCP服务器
    mcp_app.run() 