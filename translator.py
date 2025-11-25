"""
翻譯模組 - 使用 deep-translator 進行文本翻譯
"""
from deep_translator import GoogleTranslator, BaiduTranslator, DeeplTranslator
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)


class PDFTranslator:
    """PDF 翻譯器類別，封裝 deep-translator 的翻譯邏輯"""
    
    def __init__(self):
        """初始化翻譯器"""
        self.translator = None
        self.source_lang = None
        self.target_lang = 'zh-TW'  # 繁體中文
        
    def detect_language(self, text: str) -> Optional[str]:
        """
        自動偵測文本語言
        
        Args:
            text: 要偵測的文本
            
        Returns:
            語言代碼，如果偵測失敗則返回 None
        """
        try:
            # 嘗試使用 langdetect（如果已安裝）
            try:
                from langdetect import detect, LangDetectException
                detected = detect(text)
                if detected:
                    # 將 langdetect 的語言代碼轉換為 deep-translator 的格式
                    lang_map = {
                        'zh-cn': 'zh-CN',
                        'zh-tw': 'zh-TW',
                        'en': 'en',
                        'ja': 'ja',
                        'ko': 'ko',
                        'fr': 'fr',
                        'de': 'de',
                        'es': 'es',
                        'it': 'it',
                        'pt': 'pt',
                        'ru': 'ru',
                        'ar': 'ar',
                        'th': 'th',
                        'vi': 'vi',
                        'id': 'id',
                        'hi': 'hi'
                    }
                    return lang_map.get(detected.lower(), detected)
            except ImportError:
                # langdetect 未安裝，跳過
                pass
            except Exception as e:
                logger.debug(f"langdetect 偵測失敗: {e}")
        except Exception as e:
            logger.debug(f"語言偵測失敗: {e}")
        
        return None
    
    def set_source_language(self, lang: str = 'auto'):
        """
        設定來源語言
        
        Args:
            lang: 語言代碼，'auto' 表示自動偵測
        """
        self.source_lang = lang if lang != 'auto' else None
    
    def translate_text(self, text: str, source_lang: Optional[str] = None) -> str:
        """
        翻譯單段文本
        
        Args:
            text: 要翻譯的文本
            source_lang: 來源語言代碼，如果為 None 則使用自動偵測
            
        Returns:
            翻譯後的文本
        """
        if not text or not text.strip():
            return text
        
        # 過濾掉太短的文本（可能是標點符號或特殊字符）
        text_stripped = text.strip()
        if len(text_stripped) <= 1:
            # 單個字符可能是標點符號，不需要翻譯
            logger.debug(f"跳過單字符文本: {repr(text_stripped)}")
            return text
        
        # 對於很短的文本（2-5 字符），如果翻譯失敗，直接使用原文
        is_short_text = len(text_stripped) <= 5
        
        try:
            # 如果未指定來源語言，嘗試自動偵測
            if source_lang is None:
                if self.source_lang:
                    source_lang = self.source_lang
                else:
                    detected = self.detect_language(text)
                    if detected:
                        source_lang = detected
                    else:
                        source_lang = 'auto'  # 使用自動偵測
            
            # 如果來源語言是繁體中文，不需要翻譯
            if source_lang and source_lang.lower() in ['zh-tw', 'zh-tw', 'zh']:
                logger.debug(f"文字已經是繁體中文，跳過翻譯")
                return text
            
            # 使用 Google Translator（支援最多語言）
            # 如果 source_lang 是 'auto'，GoogleTranslator 會自動偵測
            # 如果文本太長，分段翻譯
            max_length = 5000  # Google 翻譯的建議長度限制
            if len(text) > max_length:
                # 分段翻譯
                logger.debug(f"文本過長 ({len(text)} 字符)，分段翻譯")
                segments = []
                current_segment = ""
                
                for sentence in text.split('. '):
                    if len(current_segment) + len(sentence) + 2 > max_length:
                        if current_segment:
                            segments.append(current_segment)
                        current_segment = sentence
                    else:
                        current_segment += ('. ' if current_segment else '') + sentence
                
                if current_segment:
                    segments.append(current_segment)
                
                translated_segments = []
                for i, segment in enumerate(segments):
                    try:
                        translator = GoogleTranslator(source=source_lang, target=self.target_lang)
                        seg_translated = translator.translate(segment)
                        if seg_translated and str(seg_translated).strip():
                            translated_segments.append(str(seg_translated).strip())
                        else:
                            logger.warning(f"分段 {i+1}/{len(segments)} 翻譯失敗，使用原文")
                            translated_segments.append(segment)
                    except Exception as seg_error:
                        logger.warning(f"分段 {i+1}/{len(segments)} 翻譯錯誤: {seg_error}，使用原文")
                        translated_segments.append(segment)
                
                translated_str = '. '.join(translated_segments)
            else:
                # 正常翻譯
                translator = GoogleTranslator(source=source_lang, target=self.target_lang)
                translated = translator.translate(text)
                
                # 檢查翻譯結果
                if translated is None:
                    if is_short_text:
                        # 短文本翻譯失敗時，靜默使用原文
                        logger.debug(f"短文本翻譯返回 None，使用原文 (文本長度: {len(text)})")
                    else:
                        logger.warning(f"翻譯返回 None，使用原文 (文本長度: {len(text)})")
                    return text
                
                # 轉換為字符串並去除空白
                translated_str = str(translated).strip()
                
                if translated_str == '':
                    if is_short_text:
                        # 短文本翻譯失敗時，靜默使用原文
                        logger.debug(f"短文本翻譯結果為空，使用原文 (文本長度: {len(text)})")
                    else:
                        logger.warning(f"翻譯結果為空字符串，使用原文 (文本長度: {len(text)})")
                    return text
            
            logger.debug(f"翻譯成功: {len(text)} 字符 -> {len(translated_str)} 字符")
            return translated_str
            
        except Exception as e:
            logger.error(f"Google 翻譯失敗: {e}, 文本: {text[:50]}...")
            # 如果 Google 翻譯失敗，嘗試重試一次
            try:
                logger.debug("嘗試重試 Google 翻譯...")
                translator = GoogleTranslator(source=source_lang, target=self.target_lang)
                translated = translator.translate(text)
                if translated and str(translated).strip():
                    logger.info("重試成功")
                    return str(translated).strip()
            except Exception as retry_error:
                logger.debug(f"重試也失敗: {retry_error}")
            
            # 如果重試也失敗，嘗試使用其他服務
            try:
                logger.debug("嘗試使用 Baidu 翻譯...")
                translator = BaiduTranslator(source=source_lang or 'auto', target='zh')
                translated = translator.translate(text)
                if translated and str(translated).strip():
                    logger.info("Baidu 翻譯成功")
                    return str(translated).strip()
                else:
                    logger.warning(f"Baidu 翻譯結果為空，使用原文")
                    return text
            except Exception as e2:
                logger.error(f"備用翻譯服務也失敗: {e2}")
                return text
    
    def translate_batch(self, texts: List[str], source_lang: Optional[str] = None) -> List[str]:
        """
        批量翻譯文本列表
        
        Args:
            texts: 要翻譯的文本列表
            source_lang: 來源語言代碼
            
        Returns:
            翻譯後的文本列表
        """
        translated_texts = []
        for text in texts:
            translated = self.translate_text(text, source_lang)
            translated_texts.append(translated)
        return translated_texts
    
    def get_supported_languages(self) -> List[str]:
        """
        獲取支援的語言列表
        
        Returns:
            支援的語言代碼列表
        """
        try:
            return GoogleTranslator().get_supported_languages(as_dict=False)
        except:
            # 返回常見語言列表
            return [
                'en', 'zh-TW', 'zh-CN', 'ja', 'ko', 'fr', 'de', 'es', 
                'it', 'pt', 'ru', 'ar', 'th', 'vi', 'id', 'hi'
            ]

