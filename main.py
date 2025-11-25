"""
PDF 翻譯器主程式 - 使用 CustomTkinter 建立 GUI 介面
"""
import customtkinter as ctk
import tkinter.filedialog as filedialog
import tkinter.messagebox as messagebox
import threading
import os
import logging
from pathlib import Path
from translator import PDFTranslator
from pdf_processor import PDFProcessor

# 設定日誌
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 設定 CustomTkinter 外觀
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class PDFTranslatorApp:
    """PDF 翻譯器應用程式主類別"""
    
    def __init__(self):
        """初始化應用程式"""
        self.root = ctk.CTk()
        self.root.title("PDF 翻譯器")
        self.root.geometry("700x600")
        
        # 初始化翻譯器和處理器
        self.translator = PDFTranslator()
        self.processor = PDFProcessor(self.translator)
        
        # 變數
        self.input_file_path = ctk.StringVar()
        self.output_file_path = ctk.StringVar()
        self.source_language = ctk.StringVar(value="auto")
        self.is_processing = False
        
        # 建立 GUI
        self.create_widgets()
        
    def create_widgets(self):
        """建立 GUI 元件"""
        # 標題
        title_label = ctk.CTkLabel(
            self.root,
            text="PDF 翻譯器",
            font=ctk.CTkFont(size=28, weight="bold")
        )
        title_label.pack(pady=20)
        
        # 輸入檔案選擇區域
        input_frame = ctk.CTkFrame(self.root)
        input_frame.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(
            input_frame,
            text="選擇 PDF 檔案：",
            font=ctk.CTkFont(size=14)
        ).pack(anchor="w", padx=10, pady=(10, 5))
        
        input_file_frame = ctk.CTkFrame(input_frame)
        input_file_frame.pack(pady=5, padx=10, fill="x")
        
        self.input_file_entry = ctk.CTkEntry(
            input_file_frame,
            textvariable=self.input_file_path,
            width=400,
            font=ctk.CTkFont(size=12)
        )
        self.input_file_entry.pack(side="left", padx=5, pady=5, fill="x", expand=True)
        
        input_browse_btn = ctk.CTkButton(
            input_file_frame,
            text="瀏覽",
            command=self.browse_input_file,
            width=100
        )
        input_browse_btn.pack(side="right", padx=5, pady=5)
        
        # 輸出檔案選擇區域
        output_frame = ctk.CTkFrame(self.root)
        output_frame.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(
            output_frame,
            text="輸出 PDF 檔案：",
            font=ctk.CTkFont(size=14)
        ).pack(anchor="w", padx=10, pady=(10, 5))
        
        output_file_frame = ctk.CTkFrame(output_frame)
        output_file_frame.pack(pady=5, padx=10, fill="x")
        
        self.output_file_entry = ctk.CTkEntry(
            output_file_frame,
            textvariable=self.output_file_path,
            width=400,
            font=ctk.CTkFont(size=12)
        )
        self.output_file_entry.pack(side="left", padx=5, pady=5, fill="x", expand=True)
        
        output_browse_btn = ctk.CTkButton(
            output_file_frame,
            text="瀏覽",
            command=self.browse_output_file,
            width=100
        )
        output_browse_btn.pack(side="right", padx=5, pady=5)
        
        # 語言選擇區域
        language_frame = ctk.CTkFrame(self.root)
        language_frame.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(
            language_frame,
            text="來源語言：",
            font=ctk.CTkFont(size=14)
        ).pack(anchor="w", padx=10, pady=(10, 5))
        
        # 常見語言選項
        languages = [
            "auto - 自動偵測",
            "en - 英語",
            "ja - 日語",
            "ko - 韓語",
            "fr - 法語",
            "de - 德語",
            "es - 西班牙語",
            "it - 義大利語",
            "pt - 葡萄牙語",
            "ru - 俄語",
            "ar - 阿拉伯語",
            "th - 泰語",
            "vi - 越南語",
            "id - 印尼語",
            "hi - 印地語",
            "zh-CN - 簡體中文"
        ]
        
        self.language_menu = ctk.CTkComboBox(
            language_frame,
            values=languages,
            variable=self.source_language,
            width=300,
            font=ctk.CTkFont(size=12)
        )
        self.language_menu.pack(padx=10, pady=5)
        
        ctk.CTkLabel(
            language_frame,
            text="目標語言：繁體中文 (zh-TW)",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        ).pack(anchor="w", padx=10, pady=(5, 10))
        
        # 進度條
        self.progress_bar = ctk.CTkProgressBar(self.root)
        self.progress_bar.pack(pady=10, padx=20, fill="x")
        self.progress_bar.set(0)
        
        # 狀態標籤
        self.status_label = ctk.CTkLabel(
            self.root,
            text="準備就緒",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.status_label.pack(pady=5)
        
        # 翻譯按鈕
        self.translate_btn = ctk.CTkButton(
            self.root,
            text="開始翻譯",
            command=self.start_translation,
            font=ctk.CTkFont(size=16, weight="bold"),
            height=40,
            width=200
        )
        self.translate_btn.pack(pady=20)
        
    def browse_input_file(self):
        """瀏覽輸入檔案"""
        file_path = filedialog.askopenfilename(
            title="選擇 PDF 檔案",
            filetypes=[("PDF 檔案", "*.pdf"), ("所有檔案", "*.*")]
        )
        if file_path:
            self.input_file_path.set(file_path)
            # 自動設定輸出檔案路徑
            if not self.output_file_path.get():
                input_path = Path(file_path)
                output_path = input_path.parent / f"{input_path.stem}_translated.pdf"
                self.output_file_path.set(str(output_path))
    
    def browse_output_file(self):
        """瀏覽輸出檔案"""
        file_path = filedialog.asksaveasfilename(
            title="儲存翻譯後的 PDF",
            defaultextension=".pdf",
            filetypes=[("PDF 檔案", "*.pdf"), ("所有檔案", "*.*")]
        )
        if file_path:
            self.output_file_path.set(file_path)
    
    def get_source_language_code(self) -> str:
        """從選擇的語言字串中提取語言代碼"""
        lang_str = self.source_language.get()
        if lang_str.startswith("auto"):
            return None
        # 提取語言代碼（例如 "en - 英語" -> "en"）
        lang_code = lang_str.split(" - ")[0].strip()
        return lang_code if lang_code != "auto" else None
    
    def update_status(self, message: str, progress: float = None):
        """更新狀態標籤和進度條"""
        self.status_label.configure(text=message)
        if progress is not None:
            self.progress_bar.set(progress)
        self.root.update_idletasks()
    
    def start_translation(self):
        """開始翻譯流程"""
        if self.is_processing:
            messagebox.showwarning("警告", "翻譯正在進行中，請稍候...")
            return
        
        # 驗證輸入
        input_path = self.input_file_path.get()
        output_path = self.output_file_path.get()
        
        if not input_path:
            messagebox.showerror("錯誤", "請選擇輸入 PDF 檔案！")
            return
        
        if not os.path.exists(input_path):
            messagebox.showerror("錯誤", "輸入檔案不存在！")
            return
        
        if not output_path:
            messagebox.showerror("錯誤", "請指定輸出 PDF 檔案路徑！")
            return
        
        # 檢查輸出目錄是否存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            try:
                os.makedirs(output_dir)
            except Exception as e:
                messagebox.showerror("錯誤", f"無法建立輸出目錄：{e}")
                return
        
        # 在背景執行緒中執行翻譯
        self.is_processing = True
        self.translate_btn.configure(state="disabled", text="翻譯中...")
        self.update_status("正在初始化...", 0.1)
        
        thread = threading.Thread(
            target=self.translate_pdf,
            args=(input_path, output_path),
            daemon=True
        )
        thread.start()
    
    def translate_pdf(self, input_path: str, output_path: str):
        """執行 PDF 翻譯（在背景執行緒中執行）"""
        try:
            # 獲取來源語言
            source_lang = self.get_source_language_code()
            
            # 更新狀態 - 提取內容
            self.update_status("正在提取 PDF 內容...", 0.1)
            
            # 提取內容
            pages_content = self.processor.extract_content(input_path)
            total_pages = len(pages_content)
            
            if total_pages == 0:
                raise ValueError("PDF 檔案中沒有可提取的內容")
            
            # 更新狀態 - 翻譯內容
            self.update_status(f"正在翻譯內容 (共 {total_pages} 頁)...", 0.3)
            
            # 翻譯內容
            translated_pages = self.processor.translate_content(pages_content, source_lang)
            
            # 更新狀態 - 重新生成 PDF
            self.update_status("正在重新生成 PDF...", 0.8)
            
            # 重新生成 PDF
            self.processor.regenerate_pdf(translated_pages, output_path)
            
            # 完成
            self.update_status("翻譯完成！", 1.0)
            messagebox.showinfo("成功", f"PDF 翻譯完成！\n\n輸入檔案：{input_path}\n輸出檔案：{output_path}\n\n共處理 {total_pages} 頁")
            
        except FileNotFoundError as e:
            error_msg = f"找不到檔案：{str(e)}"
            logger.error(error_msg)
            self.update_status("翻譯失敗", 0.0)
            messagebox.showerror("錯誤", error_msg)
        except ValueError as e:
            error_msg = f"檔案格式錯誤：{str(e)}"
            logger.error(error_msg)
            self.update_status("翻譯失敗", 0.0)
            messagebox.showerror("錯誤", error_msg)
        except PermissionError as e:
            error_msg = f"權限不足，無法寫入檔案：{str(e)}\n\n請確認輸出檔案路徑是否正確，或檔案是否被其他程式開啟。"
            logger.error(error_msg)
            self.update_status("翻譯失敗", 0.0)
            messagebox.showerror("錯誤", error_msg)
        except Exception as e:
            logger.error(f"翻譯失敗: {e}", exc_info=True)
            error_msg = f"翻譯失敗：{str(e)}\n\n請檢查：\n1. PDF 檔案是否損壞\n2. 網路連線是否正常（翻譯需要網路）\n3. 輸出目錄是否有寫入權限"
            self.update_status("翻譯失敗", 0.0)
            messagebox.showerror("錯誤", error_msg)
        
        finally:
            # 重置狀態
            self.is_processing = False
            self.translate_btn.configure(state="normal", text="開始翻譯")
            self.update_status("準備就緒", 0.0)
    
    def run(self):
        """執行應用程式"""
        self.root.mainloop()


def main():
    """主函數"""
    app = PDFTranslatorApp()
    app.run()


if __name__ == "__main__":
    main()

