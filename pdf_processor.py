"""
PDF 處理模組 - 處理 PDF 文件的提取、翻譯和重新生成
"""
import fitz  # PyMuPDF
from typing import List, Dict, Optional
import os
import logging
from translator import PDFTranslator

logger = logging.getLogger(__name__)


class PDFProcessor:
    """PDF 處理器類別，負責提取、翻譯和重新生成 PDF"""
    
    def __init__(self, translator: PDFTranslator):
        """
        初始化 PDF 處理器
        
        Args:
            translator: PDFTranslator 實例
        """
        self.translator = translator
        self.original_doc = None
        self.translated_doc = None
        
    def extract_content(self, pdf_path: str) -> List[Dict]:
        """
        從 PDF 中提取內容，包括文字、圖片和格式資訊
        
        Args:
            pdf_path: PDF 文件路徑
            
        Returns:
            包含頁面內容的字典列表
        """
        try:
            if not os.path.exists(pdf_path):
                raise FileNotFoundError(f"PDF 檔案不存在: {pdf_path}")
            
            self.original_doc = fitz.open(pdf_path)
            
            if len(self.original_doc) == 0:
                raise ValueError("PDF 檔案為空或損壞")
            
            pages_content = []
            
            for page_num in range(len(self.original_doc)):
                page = self.original_doc[page_num]
                page_dict = {
                    'page_num': page_num,
                    'text_blocks': [],
                    'images': [],
                    'page_rect': page.rect,
                    'rotation': page.rotation
                }
                
                # 提取文字塊（保留位置和格式資訊）
                text_dict = page.get_text("dict")
                logger.debug(f"頁面 {page_num}: 找到 {len(text_dict.get('blocks', []))} 個區塊")
                
                for block in text_dict.get("blocks", []):
                    if "lines" in block:  # 文字塊
                        block_text = ""
                        block_rect = None
                        font_info = {}
                        
                        for line in block.get("lines", []):
                            line_text = ""
                            for span in line.get("spans", []):
                                if block_rect is None:
                                    block_rect = fitz.Rect(span["bbox"])
                                else:
                                    block_rect = block_rect | fitz.Rect(span["bbox"])
                                
                                line_text += span["text"]
                                
                                # 保存字體資訊
                                if not font_info:
                                    font_info = {
                                        'font': span.get("font", "helv"),
                                        'size': span.get("size", 12),
                                        'flags': span.get("flags", 0),
                                        'color': span.get("color", 0)
                                    }
                            
                            if line_text.strip():
                                block_text += line_text + "\n"
                        
                        if block_text.strip() and block_rect:
                            # 確保有有效的字體資訊
                            if not font_info:
                                font_info = {
                                    'font': 'helv',
                                    'size': 12,
                                    'flags': 0,
                                    'color': 0
                                }
                            page_dict['text_blocks'].append({
                                'text': block_text.strip(),
                                'rect': block_rect,
                                'font_info': font_info
                            })
                            logger.debug(f"提取文字塊 (頁面 {page_num}): {len(block_text)} 字符")
                    
                    elif "image" in block:  # 圖片塊
                        try:
                            xref = block["image"]
                            image_bytes = None
                            image_ext = "png"
                            
                            # 檢查 xref 類型
                            if isinstance(xref, int):
                                # 標準 xref 引用
                                try:
                                    base_image = self.original_doc.extract_image(xref)
                                    if base_image:
                                        image_bytes = base_image.get("image")
                                        image_ext = base_image.get("ext", "png")
                                except Exception as e:
                                    logger.debug(f"無法通過 xref 提取圖片 (頁面 {page_num}, xref: {xref}): {e}")
                            
                            # 如果 xref 是 bytes，可能是直接的圖片數據
                            if not image_bytes and isinstance(xref, bytes):
                                # 檢查是否是有效的圖片數據（JPEG/PNG 等）
                                if xref.startswith(b'\xff\xd8\xff'):  # JPEG
                                    image_bytes = xref
                                    image_ext = "jpg"
                                elif xref.startswith(b'\x89PNG'):  # PNG
                                    image_bytes = xref
                                    image_ext = "png"
                                else:
                                    logger.debug(f"無法識別的圖片數據格式 (頁面 {page_num})")
                            
                            if not image_bytes:
                                logger.debug(f"無法提取圖片數據 (頁面 {page_num})")
                                continue
                            
                            # 獲取圖片位置
                            image_rect = fitz.Rect(block["bbox"])
                            
                            page_dict['images'].append({
                                'image_bytes': image_bytes,
                                'ext': image_ext,
                                'rect': image_rect,
                                'xref': xref if isinstance(xref, int) else None
                            })
                        except Exception as e:
                            logger.warning(f"提取圖片失敗 (頁面 {page_num}): {e}")
                
                pages_content.append(page_dict)
                logger.info(f"頁面 {page_num}: 提取了 {len(page_dict['text_blocks'])} 個文字塊, {len(page_dict['images'])} 張圖片")
            
            total_text_blocks = sum(len(p['text_blocks']) for p in pages_content)
            total_images = sum(len(p['images']) for p in pages_content)
            logger.info(f"總共提取: {len(pages_content)} 頁, {total_text_blocks} 個文字塊, {total_images} 張圖片")
            return pages_content
            
        except Exception as e:
            logger.error(f"提取 PDF 內容失敗: {e}")
            raise
    
    def translate_content(self, pages_content: List[Dict], source_lang: Optional[str] = None) -> List[Dict]:
        """
        翻譯提取的內容
        
        Args:
            pages_content: 頁面內容列表
            source_lang: 來源語言代碼
            
        Returns:
            翻譯後的頁面內容列表
        """
        translated_pages = []
        total_blocks = sum(len(page['text_blocks']) for page in pages_content)
        processed_blocks = 0
        
        for page_num, page_dict in enumerate(pages_content):
            try:
                translated_page = page_dict.copy()
                translated_page['text_blocks'] = []
                
                # 翻譯每個文字塊
                for block_idx, text_block in enumerate(page_dict['text_blocks']):
                    try:
                        original_text = text_block['text']
                        if not original_text or not original_text.strip():
                            # 跳過空文字塊
                            continue
                        
                        translated_text = self.translator.translate_text(original_text, source_lang)
                        
                        # 確保翻譯結果是有效的字符串
                        if translated_text is None:
                            logger.warning(f"翻譯返回 None，使用原文 (頁面 {page_num}, 區塊 {block_idx})")
                            translated_text = original_text
                        else:
                            translated_text = str(translated_text).strip()
                            if translated_text == '':
                                logger.warning(f"翻譯結果為空字符串，使用原文 (頁面 {page_num}, 區塊 {block_idx})")
                                translated_text = original_text
                        
                        translated_block = text_block.copy()
                        translated_block['text'] = translated_text
                        translated_page['text_blocks'].append(translated_block)
                        
                        processed_blocks += 1
                        
                        # 每處理 10 個區塊記錄一次進度
                        if processed_blocks % 10 == 0:
                            logger.debug(f"已翻譯 {processed_blocks}/{total_blocks} 個文字塊")
                        
                    except Exception as e:
                        logger.error(f"翻譯文字塊失敗 (頁面 {page_num}, 區塊 {block_idx}): {e}")
                        # 翻譯失敗時使用原文
                        translated_block = text_block.copy()
                        translated_page['text_blocks'].append(translated_block)
                        processed_blocks += 1
                
                translated_pages.append(translated_page)
                logger.debug(f"頁面 {page_num} 翻譯完成: {len(translated_page['text_blocks'])} 個文字塊")
                
            except Exception as e:
                logger.error(f"翻譯頁面失敗 (頁面 {page_num}): {e}")
                # 如果整個頁面翻譯失敗，保留原始內容
                translated_pages.append(page_dict)
        
        total_translated_blocks = sum(len(p['text_blocks']) for p in translated_pages)
        logger.info(f"翻譯完成: {processed_blocks}/{total_blocks} 個文字塊處理完成，共 {total_translated_blocks} 個文字塊將被插入")
        return translated_pages
    
    def regenerate_pdf(self, translated_pages: List[Dict], output_path: str):
        """
        重新生成 PDF，保留原始格式和圖片
        
        Args:
            translated_pages: 翻譯後的頁面內容列表
            output_path: 輸出 PDF 路徑
        """
        try:
            # 檢查輸出目錄
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
            
            # 創建新的 PDF 文件
            new_doc = fitz.open()
            
            # 查找系統中文字體
            chinese_font_name = None
            chinese_font_path = None
            try:
                import sys
                if sys.platform == 'win32':
                    font_paths = [
                        (r'C:\Windows\Fonts\msjh.ttc', 'msjh'),  # 微軟正黑體
                        (r'C:\Windows\Fonts\mingliu.ttc', 'mingliu'),  # 新細明體
                        (r'C:\Windows\Fonts\simhei.ttf', 'simhei'),  # 黑體
                    ]
                    for font_path, font_name in font_paths:
                        if os.path.exists(font_path):
                            chinese_font_name = font_name
                            chinese_font_path = font_path
                            logger.info(f"找到中文字體: {font_path} (名稱: {font_name})")
                            break
            except Exception as e:
                logger.debug(f"字體查找失敗: {e}")
            
            for page_num, page_dict in enumerate(translated_pages):
                # 創建新頁面，使用原始頁面尺寸
                page_rect = page_dict['page_rect']
                new_page = new_doc.new_page(width=page_rect.width, height=page_rect.height)
                
                # 在頁面上嵌入中文字體（如果可用）
                page_chinese_font = None
                if chinese_font_path:
                    try:
                        page_chinese_font = new_page.insert_font(fontname=chinese_font_name, fontfile=chinese_font_path)
                        if page_chinese_font:
                            logger.debug(f"頁面 {page_num}: 成功嵌入中文字體")
                    except Exception as e:
                        logger.debug(f"頁面 {page_num}: 嵌入字體失敗: {e}")
                
                # 先插入翻譯後的文字（在底層）
                # 收集所有圖片的矩形，用於檢查重疊和後續插入
                image_rects = [img_info['rect'] for img_info in page_dict['images']]
                images_to_insert = page_dict['images']  # 保存圖片信息供後續使用
                
                text_blocks_inserted = 0
                for text_block in page_dict['text_blocks']:
                    try:
                        text = text_block.get('text', '')
                        if not text or not text.strip():
                            logger.debug(f"跳過空文字塊 (頁面 {page_num})")
                            continue
                            
                        rect = text_block['rect']
                        
                        # 檢查文字是否與圖片重疊
                        text_overlaps_image = False
                        for img_rect in image_rects:
                            # 檢查矩形是否重疊
                            if not (rect.x1 < img_rect.x0 or rect.x0 > img_rect.x1 or 
                                   rect.y1 < img_rect.y0 or rect.y0 > img_rect.y1):
                                text_overlaps_image = True
                                logger.debug(f"文字塊與圖片重疊 (頁面 {page_num}): 文字={rect}, 圖片={img_rect}")
                                # 如果文字與圖片重疊，調整文字位置到圖片下方
                                # 將文字移到圖片下方
                                overlap_height = rect.y1 - rect.y0
                                new_y0 = img_rect.y1 + 5  # 圖片下方 5 像素
                                new_y1 = new_y0 + overlap_height
                                rect = fitz.Rect(rect.x0, new_y0, rect.x1, new_y1)
                                logger.debug(f"調整文字位置到圖片下方: {rect}")
                                break
                        font_info = text_block['font_info']
                        
                        # 設定字體 - 對於中文文本，必須使用支持中文的字體
                        # 檢查文本是否包含中文字符
                        has_chinese = any('\u4e00' <= char <= '\u9fff' for char in text)
                        
                        if has_chinese:
                            # 對於中文，使用嵌入的中文字體（如果可用）
                            if page_chinese_font is not None and chinese_font_name:
                                fontname = chinese_font_name
                            else:
                                # 如果無法載入字體，不指定 fontname，讓 PyMuPDF 自動處理
                                fontname = None
                        else:
                            # 對於非中文文本，使用原始字體
                            original_fontname = font_info.get('font', 'helv')
                            # 映射常見字體到標準字體
                            font_mapping = {
                                'helv': 'helv',
                                'times': 'times-roman',
                                'courier': 'courier',
                                'symbol': 'symbol',
                                'zapf': 'zapfdingbats'
                            }
                            # 簡化字體名稱（只取前4個字符）
                            font_key = original_fontname.lower()[:4] if original_fontname else 'helv'
                            fontname = font_mapping.get(font_key, 'helv')  # 預設使用 helv
                        
                        fontsize = max(8, min(font_info.get('size', 12), 72))  # 限制字體大小範圍
                        color = font_info.get('color', 0)
                        
                        # 將顏色從整數轉換為 RGB 元組
                        if isinstance(color, int) and color != 0:
                            r = (color >> 16) & 0xFF
                            g = (color >> 8) & 0xFF
                            b = color & 0xFF
                            color_rgb = (r / 255.0, g / 255.0, b / 255.0)
                        else:
                            color_rgb = (0, 0, 0)  # 預設黑色
                        
                        # 確保座標在頁面範圍內
                        x0 = max(0, min(rect.x0, page_rect.width))
                        y0 = max(0, min(rect.y0, page_rect.height))
                        
                        # 使用 insert_textbox 來更好地處理多行文字
                        text_inserted = False
                        try:
                            # 確保矩形在頁面範圍內且有效
                            safe_rect = fitz.Rect(
                                max(0, min(rect.x0, page_rect.width - 10)),
                                max(0, min(rect.y0, page_rect.height - 10)),
                                min(max(rect.x1, rect.x0 + 10), page_rect.width),
                                min(max(rect.y1, rect.y0 + 10), page_rect.height)
                            )
                            
                            # 確保矩形有效（寬度和高度 > 0）
                            if safe_rect.width > 0 and safe_rect.height > 0:
                                # 對於中文，使用支持中文的字體
                                if has_chinese:
                                    if fontname:
                                        rc = new_page.insert_textbox(
                                            safe_rect,
                                            text,
                                            fontsize=fontsize,
                                            fontname=fontname,
                                            color=color_rgb,
                                            align=0  # 左對齊
                                        )
                                    else:
                                        # 不指定 fontname，讓 PyMuPDF 自動處理
                                        rc = new_page.insert_textbox(
                                            safe_rect,
                                            text,
                                            fontsize=fontsize,
                                            color=color_rgb,
                                            align=0  # 左對齊
                                        )
                                else:
                                    # 對於非中文，使用指定字體
                                    rc = new_page.insert_textbox(
                                        safe_rect,
                                        text,
                                        fontsize=fontsize,
                                        fontname=fontname,
                                        color=color_rgb,
                                        align=0  # 左對齊
                                    )
                                # 如果返回值 >= 0，表示成功
                                if rc >= 0:
                                    text_inserted = True
                                    logger.debug(f"成功使用 textbox 插入文字 (頁面 {page_num})")
                                else:
                                    logger.debug(f"文字框溢出 (rc={rc})，使用逐行插入")
                            else:
                                logger.debug(f"矩形無效，使用逐行插入")
                        except Exception as e:
                            logger.debug(f"insert_textbox 失敗 (頁面 {page_num}): {e}，使用逐行插入")
                        
                        # 如果 textbox 失敗，使用逐行插入
                        if not text_inserted:
                            lines = text.split('\n')
                            y_offset = 0
                            line_height = fontsize * 1.2
                            
                            for line in lines:
                                if line.strip():
                                    try:
                                        # 確保 Y 座標在頁面範圍內
                                        y_pos = min(y0 + y_offset, page_rect.height - fontsize)
                                        if y_pos < 0:
                                            break
                                        
                                        # 嘗試插入文字
                                        try:
                                            if has_chinese:
                                                # 對於中文，使用支持中文的字體
                                                if fontname:
                                                    new_page.insert_text(
                                                        (x0, y_pos),
                                                        line.strip(),
                                                        fontsize=fontsize,
                                                        fontname=fontname,
                                                        color=color_rgb,
                                                        render_mode=0  # 填充模式
                                                    )
                                                else:
                                                    # 不指定 fontname，讓 PyMuPDF 自動處理
                                                    new_page.insert_text(
                                                        (x0, y_pos),
                                                        line.strip(),
                                                        fontsize=fontsize,
                                                        color=color_rgb,
                                                        render_mode=0  # 填充模式
                                                    )
                                            else:
                                                # 對於非中文，使用指定字體
                                                new_page.insert_text(
                                                    (x0, y_pos),
                                                    line.strip(),
                                                    fontsize=fontsize,
                                                    fontname=fontname,
                                                    color=color_rgb,
                                                    render_mode=0  # 填充模式
                                                )
                                            text_inserted = True  # 至少有一行成功插入
                                        except Exception as font_error:
                                            # 如果指定字體失敗，嘗試使用預設字體
                                            logger.debug(f"使用指定字體失敗，嘗試預設字體: {font_error}")
                                            try:
                                                new_page.insert_text(
                                                    (x0, y_pos),
                                                    line.strip(),
                                                    fontsize=fontsize,
                                                    color=color_rgb
                                                )
                                                text_inserted = True
                                            except Exception as simple_error:
                                                logger.warning(f"插入單行文字失敗: {simple_error}, 文字: {line[:30]}...")
                                    except Exception as line_error:
                                        logger.warning(f"處理單行文字失敗: {line_error}, 文字: {line[:30]}...")
                                
                                y_offset += line_height
                                
                                # 如果超出矩形範圍或頁面範圍，停止插入
                                if y0 + y_offset > min(rect.y1, page_rect.height):
                                    break
                        
                        if text_inserted:
                            text_blocks_inserted += 1
                        else:
                            logger.warning(f"文字塊插入失敗 (頁面 {page_num}): 所有插入方法都失敗，文字: {text[:50] if 'text' in locals() else '空'}...")
                                    
                    except Exception as e:
                        logger.warning(f"插入文字塊失敗 (頁面 {page_num}): {e}, 文字: {text[:50] if 'text' in locals() else '空'}...")
                
                if text_blocks_inserted > 0:
                    logger.info(f"頁面 {page_num}: 成功插入 {text_blocks_inserted}/{len(page_dict['text_blocks'])} 個文字塊")
                else:
                    logger.warning(f"頁面 {page_num}: 沒有成功插入任何文字塊！(共 {len(page_dict['text_blocks'])} 個文字塊)")
                
                # 然後插入圖片（在文字上方，這樣圖片不會被文字覆蓋）
                images_inserted = 0
                for img_idx, image_info in enumerate(images_to_insert):
                    try:
                        image_rect = image_info['rect']
                        image_bytes = image_info['image_bytes']
                        image_ext = image_info.get('ext', 'png')
                        
                        if not image_bytes:
                            logger.warning(f"圖片數據為空 (頁面 {page_num}, 圖片 {img_idx})")
                            continue
                        
                        # 確保矩形有效
                        if image_rect.width <= 0 or image_rect.height <= 0:
                            logger.warning(f"圖片矩形無效 (頁面 {page_num}, 圖片 {img_idx}): {image_rect}")
                            continue
                        
                        # 檢查矩形是否有效
                        img_width = image_rect.width
                        img_height = image_rect.height
                        
                        if img_width <= 0 or img_height <= 0:
                            logger.warning(f"圖片尺寸無效 (頁面 {page_num}, 圖片 {img_idx}): 寬度={img_width}, 高度={img_height}, 矩形={image_rect}")
                            continue
                        
                        # 確保矩形在頁面範圍內（簡單調整，不改變尺寸）
                        x0 = max(0, min(image_rect.x0, page_rect.width - 1))
                        y0 = max(0, min(image_rect.y0, page_rect.height - 1))
                        x1 = min(image_rect.x1, page_rect.width)
                        y1 = min(image_rect.y1, page_rect.height)
                        
                        # 如果調整後尺寸仍然有效，使用調整後的矩形
                        if x1 > x0 and y1 > y0:
                            safe_image_rect = fitz.Rect(x0, y0, x1, y1)
                        else:
                            # 如果調整後無效，使用原始矩形
                            safe_image_rect = image_rect
                            logger.debug(f"使用原始矩形 (頁面 {page_num}, 圖片 {img_idx})")
                        
                        # 插入圖片
                        try:
                            new_page.insert_image(safe_image_rect, stream=image_bytes)
                            images_inserted += 1
                            logger.info(f"成功插入圖片 (頁面 {page_num}, 圖片 {img_idx}, 格式: {image_ext}, 大小: {len(image_bytes)} 字節, 矩形: {safe_image_rect})")
                        except Exception as insert_error:
                            logger.warning(f"insert_image 失敗 (頁面 {page_num}, 圖片 {img_idx}): {insert_error}, 矩形: {safe_image_rect}")
                            # 嘗試使用原始矩形
                            try:
                                new_page.insert_image(image_rect, stream=image_bytes)
                                images_inserted += 1
                                logger.info(f"使用原始矩形插入圖片成功 (頁面 {page_num}, 圖片 {img_idx})")
                            except Exception as fallback_error:
                                logger.warning(f"使用原始矩形也失敗: {fallback_error}")
                    except Exception as e:
                        logger.warning(f"插入圖片失敗 (頁面 {page_num}, 圖片 {img_idx}): {e}")
                
                if len(images_to_insert) > 0:
                    logger.info(f"頁面 {page_num}: 成功插入 {images_inserted}/{len(images_to_insert)} 張圖片")
                
                # 設定頁面旋轉
                if page_dict.get('rotation'):
                    try:
                        new_page.set_rotation(page_dict['rotation'])
                    except Exception as e:
                        logger.warning(f"設定頁面旋轉失敗 (頁面 {page_num}): {e}")
            
            # 保存新 PDF
            try:
                new_doc.save(output_path, garbage=4, deflate=True)
                total_text_blocks = sum(len(page['text_blocks']) for page in translated_pages)
                total_images = sum(len(page['images']) for page in translated_pages)
                
                # 驗證生成的 PDF 是否有內容
                verify_doc = fitz.open(output_path)
                total_pages = len(verify_doc)
                pages_with_text = 0
                for page_num in range(total_pages):
                    page = verify_doc[page_num]
                    text = page.get_text().strip()
                    if text:
                        pages_with_text += 1
                verify_doc.close()
                
                logger.info(f"PDF 已成功生成: {output_path}")
                logger.info(f"  統計: {len(translated_pages)} 頁, {total_text_blocks} 個文字塊, {total_images} 張圖片")
                logger.info(f"  驗證: {pages_with_text}/{total_pages} 頁包含文字內容")
                
                if pages_with_text == 0:
                    logger.error("警告: 生成的 PDF 中沒有任何文字內容！")
                    
            except Exception as e:
                logger.error(f"保存 PDF 失敗: {e}")
                raise
            finally:
                new_doc.close()
            
        except Exception as e:
            logger.error(f"重新生成 PDF 失敗: {e}")
            if 'new_doc' in locals():
                try:
                    new_doc.close()
                except:
                    pass
            raise
    
    def process_pdf(self, input_path: str, output_path: str, source_lang: Optional[str] = None):
        """
        完整的 PDF 處理流程：提取、翻譯、重新生成
        
        Args:
            input_path: 輸入 PDF 路徑
            output_path: 輸出 PDF 路徑
            source_lang: 來源語言代碼
        """
        try:
            # 提取內容
            logger.info("正在提取 PDF 內容...")
            pages_content = self.extract_content(input_path)
            
            # 翻譯內容
            logger.info("正在翻譯內容...")
            translated_pages = self.translate_content(pages_content, source_lang)
            
            # 重新生成 PDF
            logger.info("正在重新生成 PDF...")
            self.regenerate_pdf(translated_pages, output_path)
            
            logger.info("PDF 處理完成！")
            
        except FileNotFoundError as e:
            error_msg = f"找不到輸入檔案: {str(e)}"
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)
        except ValueError as e:
            error_msg = f"PDF 檔案格式錯誤: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        except Exception as e:
            error_msg = f"處理 PDF 失敗: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg)
        finally:
            if self.original_doc:
                try:
                    self.original_doc.close()
                except:
                    pass

