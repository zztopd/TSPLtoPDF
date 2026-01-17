import re
import os
import tempfile
import threading
import subprocess
import sys
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth

# Проверяем наличие библиотек для генерации штрихкодов
try:
    import barcode
    from barcode.writer import ImageWriter
    BARCODE_AVAILABLE = True
except ImportError:
    BARCODE_AVAILABLE = False
    print("Внимание: библиотека 'python-barcode' не установлена.")

try:
    import qrcode
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False
    print("Внимание: библиотека 'qrcode' не установлена.")

# GUI библиотека
try:
    import tkinter as tk
    from tkinter import scrolledtext, filedialog, messagebox
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False
    print("Внимание: библиотека 'tkinter' не установлена.")


class TSPLToPDF:
    def __init__(self, output_file="tspl_output.pdf", wrap_text=True, wrap_width_mm=None):
        self.output_file = output_file
        self.commands = []
        self.page_width_mm = 100  # default
        self.page_height_mm = 150  # default
        self.wrap_text = wrap_text
        self.wrap_width_mm = wrap_width_mm
        self.setup_fonts()
    
    def setup_fonts(self):
        """Настраиваем шрифты с поддержкой кириллицы"""
        font_paths = [
            "C:\\Windows\\Fonts\\arial.ttf",
            "C:\\Windows\\Fonts\\arial.TTF",
            "C:\\Windows\\Fonts\\Arial.ttf",
            "C:\\Windows\\Fonts\\ARIAL.TTF",
        ]
        
        arial_found = False
        for path in font_paths:
            if os.path.exists(path):
                try:
                    pdfmetrics.registerFont(TTFont('Arial', path))
                    arial_found = True
                    print(f"✓ Шрифт Arial зарегистрирован: {path}")
                    self.font_name = 'Arial'
                    break
                except Exception as e:
                    print(f"✗ Ошибка при регистрации шрифта {path}: {e}")
        
        if not arial_found:
            print("✗ Шрифт Arial не найден. Используем Times-Roman.")
            self.font_name = "Times-Roman"
    
    def mm_to_points(self, mm):
        """Конвертируем мм в пункты (1 мм = 2.83465 пунктов)"""
        return mm * 2.83465
    
    def parse_args(self, args_str):
        """Парсит строку аргументов, разделённых запятыми"""
        if not args_str:
            return []
            
        args = []
        parts = [part.strip() for part in args_str.split(',')]
        
        for part in parts:
            if not part:
                continue
            
            mm_match = re.match(r'^([\d\.]+)\s*mm$', part, re.IGNORECASE)
            if mm_match:
                args.append(float(mm_match.group(1)))
            else:
                try:
                    if '.' in part:
                        args.append(float(part))
                    else:
                        args.append(int(part))
                except ValueError:
                    args.append(part)
        
        return args
    
    def wrap_text_to_width(self, text, font_name, font_size, max_width_points):
        """Разбивает текст на строки, чтобы он помещался в заданную ширину."""
        words = text.split()
        lines = []
        current_line = []
        
        for word in words:
            test_line = ' '.join(current_line + [word])
            width = stringWidth(test_line, font_name, font_size)
            
            if width <= max_width_points:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
        
        if current_line:
            lines.append(' '.join(current_line))
        
        return lines
    
    def generate_code128(self, data, height_mm, human_readable=True):
        """Генерирует штрихкод Code128"""
        if not BARCODE_AVAILABLE:
            return None
            
        try:
            code128 = barcode.get_barcode_class('code128')
            writer_options = {
                'module_height': height_mm / 10,
                'write_text': human_readable,
                'quiet_zone': 2.0,
                'font_size': 10,
                'text_distance': 5.0,
            }
            
            barcode_instance = code128(str(data), writer=ImageWriter())
            buffer = BytesIO()
            barcode_instance.write(buffer, options=writer_options)
            buffer.seek(0)
            
            return ImageReader(buffer)
        except Exception as e:
            print(f"Ошибка при генерации Code128: {e}")
            return None
    
    def generate_qrcode(self, data, size_mm=40):
        """Генерирует QR-код"""
        if not QRCODE_AVAILABLE:
            return None
            
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=10,
                border=4,
            )
            qr.add_data(str(data))
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)
            
            return ImageReader(buffer)
        except Exception as e:
            print(f"Ошибка при генерации QR-кода: {e}")
            return None
    
    def execute_tspl(self, tspl_code):
        """Выполняет TSPL код и создает PDF"""
        lines = tspl_code.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            
            parts = line.split(None, 1)
            if not parts:
                continue
                
            command = parts[0].upper()
            args_str = parts[1] if len(parts) > 1 else ""
            
            self.commands.append((command, args_str))
        
        self.create_pdf()
    
    def create_pdf(self):
        """Создает PDF на основе команд TSPL"""
        # Определяем размер страницы из команды SIZE
        for cmd, args_str in self.commands:
            if cmd == 'SIZE':
                args = self.parse_args(args_str)
                if len(args) >= 2:
                    self.page_width_mm, self.page_height_mm = args[0], args[1]
                    print(f"Размер страницы: {self.page_width_mm} x {self.page_height_mm} мм")
                break
        
        # Создаем canvas
        page_width = self.mm_to_points(self.page_width_mm)
        page_height = self.mm_to_points(self.page_height_mm)
        
        c = canvas.Canvas(self.output_file, pagesize=(page_width, page_height))
        
        # Определяем ширину для переноса текста
        if self.wrap_width_mm is None:
            wrap_width_mm = self.page_width_mm - 20
        else:
            wrap_width_mm = self.wrap_width_mm
        
        wrap_width_points = self.mm_to_points(wrap_width_mm)
        
        # Обрабатываем команды
        for cmd, args_str in self.commands:
            args = self.parse_args(args_str)
            
            if cmd == 'CLS':
                pass
                
            elif cmd == 'TEXT':
                if len(args) >= 7:
                    x_mm, y_mm = args[0], args[1]
                    font_size_scale = args[2]
                    text = ' '.join(str(arg) for arg in args[6:])
                    
                    font_size = font_size_scale * 6
                    
                    # Разбиваем текст на строки, если нужно
                    if self.wrap_text:
                        lines = self.wrap_text_to_width(text, self.font_name, font_size, wrap_width_points)
                    else:
                        lines = [text]
                    
                    x = self.mm_to_points(x_mm)
                    y_line = page_height - self.mm_to_points(y_mm) - 10
                    
                    line_height = font_size * 1.2
                    
                    c.setFont(self.font_name, font_size)
                    
                    for i, line in enumerate(lines):
                        y = y_line - i * line_height
                        c.drawString(x, y, line)
                    
                    print(f"Текст: '{text}' в ({x_mm}, {y_mm}) мм, разбит на {len(lines)} строк")
                    
            elif cmd == 'BAR':
                if len(args) >= 4:
                    x_mm, y_mm, width_mm, height_mm = args[0], args[1], args[2], args[3]
                    
                    x = self.mm_to_points(x_mm)
                    y = page_height - self.mm_to_points(y_mm) - self.mm_to_points(height_mm)
                    width = self.mm_to_points(width_mm)
                    height = self.mm_to_points(height_mm)
                    
                    c.rect(x, y, width, height, stroke=0, fill=1)
                    print(f"Полоса: ({x_mm}, {y_mm}) {width_mm}x{height_mm} мм")
                    
            elif cmd == 'BARCODE':
                if len(args) >= 9:
                    x_mm, y_mm = args[0], args[1]
                    barcode_type = args[2]
                    height_mm = args[3]
                    human_readable = bool(args[4]) if len(args) > 4 else True
                    data = str(args[8]) if len(args) > 8 else ""
                    
                    print(f"Генерация штрихкода Code128: '{data}'")
                    
                    barcode_img = self.generate_code128(data, height_mm, human_readable)
                    
                    x = self.mm_to_points(x_mm)
                    y = page_height - self.mm_to_points(y_mm) - self.mm_to_points(height_mm)
                    
                    if barcode_img:
                        img_width, img_height = barcode_img.getSize()
                        aspect_ratio = img_width / img_height
                        
                        barcode_height = self.mm_to_points(height_mm)
                        barcode_width = barcode_height * aspect_ratio
                        
                        c.drawImage(barcode_img, x, y, barcode_width, barcode_height)
                        print(f"✓ Штрихкод Code128: '{data}' в ({x_mm}, {y_mm}) мм")
                    else:
                        barcode_width = self.mm_to_points(50)
                        barcode_height = self.mm_to_points(height_mm)
                        c.rect(x, y, barcode_width, barcode_height, stroke=0, fill=1)
                        c.setFillColorRGB(1, 1, 1)
                        c.setFont(self.font_name, 8)
                        c.drawString(x + 5, y + barcode_height/2, "CODE128")
                        c.setFillColorRGB(0, 0, 0)
                        print(f"✗ Заглушка для Code128: '{data}'")
                        
            elif cmd == 'QRCODE':
                if len(args) >= 4:
                    x_mm, y_mm = args[0], args[1]
                    size_mm = args[2]
                    data = str(args[3]) if len(args) > 3 else ""
                    
                    print(f"Генерация QR-кода: '{data}'")
                    
                    qrcode_img = self.generate_qrcode(data, size_mm)
                    
                    x = self.mm_to_points(x_mm)
                    y = page_height - self.mm_to_points(y_mm) - self.mm_to_points(size_mm)
                    
                    if qrcode_img:
                        qr_size = self.mm_to_points(size_mm)
                        c.drawImage(qrcode_img, x, y, qr_size, qr_size)
                        print(f"✓ QR-код: '{data}' в ({x_mm}, {y_mm}) мм, размер {size_mm} мм")
                    else:
                        qr_size = self.mm_to_points(size_mm)
                        c.rect(x, y, qr_size, qr_size, stroke=1, fill=0)
                        c.setFont(self.font_name, 6)
                        c.drawString(x + 5, y + qr_size/2, "QR")
                        print(f"✗ Заглушка для QR-кода: '{data}'")
        
        c.save()
        print(f"✓ PDF создан: {self.output_file}")
        print(f"✓ Использован шрифт: {self.font_name}")


class TSPLGUI:
    def __init__(self, master):
        self.master = master
        master.title("TSPL to PDF Converter")
        master.geometry("900x700")
        
        # Создаем меню
        menubar = tk.Menu(master)
        
        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="Открыть TSPL файл", command=self.open_file)
        filemenu.add_command(label="Сохранить TSPL в файл", command=self.save_file)
        filemenu.add_separator()
        filemenu.add_command(label="Выход", command=master.quit)
        menubar.add_cascade(label="Файл", menu=filemenu)
        
        helpmenu = tk.Menu(menubar, tearoff=0)
        helpmenu.add_command(label="О программе", command=self.about)
        helpmenu.add_command(label="Установить библиотеки", command=self.install_libraries)
        menubar.add_cascade(label="Помощь", menu=helpmenu)
        
        master.config(menu=menubar)
        
        # Основной интерфейс
        tk.Label(master, text="Введите TSPL код:", font=("Arial", 12, "bold")).pack(anchor='w', padx=15, pady=(10, 5))
        
        self.text_area = scrolledtext.ScrolledText(master, wrap=tk.WORD, width=100, height=15, font=("Courier", 10))
        self.text_area.pack(padx=15, pady=5)
        
        # Вставить пример кода по умолчанию
        default_tspl = """SIZE 100 mm, 150 mm
CLS
TEXT 10 mm, 20 mm, 2.5, 0, 1, 1, Пример этикетки со штрихкодами
BAR 10 mm, 40 mm, 80 mm, 2 mm
BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, TEST-12345
QRCODE 10 mm, 100 mm, 30, https://example.com/product/TEST-12345
PRINT 1"""
        
        self.text_area.insert(tk.END, default_tspl)
        
        # Фрейм для кнопок
        button_frame = tk.Frame(master)
        button_frame.pack(pady=10)
        
        self.convert_button = tk.Button(button_frame, text="📄 Конвертировать в PDF", command=self.convert, 
                                       bg="lightblue", font=("Arial", 10, "bold"), padx=20, pady=5)
        self.convert_button.pack(side=tk.LEFT, padx=5)
        
        self.preview_button = tk.Button(button_frame, text="👁️ Предпросмотр", command=self.preview,
                                       bg="lightgreen", font=("Arial", 10), padx=20, pady=5)
        self.preview_button.pack(side=tk.LEFT, padx=5)
        
        # Фрейм для настроек
        settings_frame = tk.LabelFrame(master, text="Настройки текста", font=("Arial", 10, "bold"), padx=15, pady=10)
        settings_frame.pack(fill="x", padx=15, pady=10)
        
        self.wrap_var = tk.BooleanVar(value=True)
        wrap_check = tk.Checkbutton(settings_frame, text="Автоматический перенос текста", 
                                   variable=self.wrap_var, font=("Arial", 10))
        wrap_check.grid(row=0, column=0, sticky='w')
        
        tk.Label(settings_frame, text="Макс. ширина текста (мм):", font=("Arial", 10)).grid(row=0, column=1, sticky='e', padx=(20, 0))
        self.wrap_width_entry = tk.Entry(settings_frame, width=10, font=("Arial", 10))
        self.wrap_width_entry.insert(0, "80")
        self.wrap_width_entry.grid(row=0, column=2, sticky='w', padx=5)
        
        # Статус библиотек
        lib_frame = tk.Frame(master)
        lib_frame.pack(fill="x", padx=15, pady=5)
        
        barcode_status = "✓" if BARCODE_AVAILABLE else "✗"
        qrcode_status = "✓" if QRCODE_AVAILABLE else "✗"
        
        tk.Label(lib_frame, text=f"Code128: {barcode_status}  QR: {qrcode_status}", 
                font=("Arial", 9), fg="green" if (BARCODE_AVAILABLE and QRCODE_AVAILABLE) else "red").pack(side=tk.LEFT)
        
        # Поле для вывода логов
        tk.Label(master, text="Лог выполнения:", font=("Arial", 12, "bold")).pack(anchor='w', padx=15, pady=(10, 5))
        
        self.log_area = scrolledtext.ScrolledText(master, wrap=tk.WORD, width=100, height=10, 
                                                 font=("Courier", 9), state='disabled')
        self.log_area.pack(padx=15, pady=(0, 15))
        
    def log(self, message):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.log_area.configure(state='disabled')
        self.master.update()
        
    def open_file(self):
        filename = filedialog.askopenfilename(filetypes=[("TSPL files", "*.tspl"), ("Text files", "*.txt"), ("All files", "*.*")])
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()
                    self.text_area.delete(1.0, tk.END)
                    self.text_area.insert(tk.END, content)
                self.log(f"✓ Загружен файл: {filename}")
            except Exception as e:
                self.log(f"✗ Ошибка при загрузке файла: {e}")
                
    def save_file(self):
        filename = filedialog.asksaveasfilename(defaultextension=".tspl", 
                                               filetypes=[("TSPL files", "*.tspl"), ("Text files", "*.txt"), ("All files", "*.*")])
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    content = self.text_area.get(1.0, tk.END)
                    f.write(content)
                self.log(f"✓ Файл сохранен: {filename}")
            except Exception as e:
                self.log(f"✗ Ошибка при сохранении файла: {e}")
                
    def about(self):
        about_text = """TSPL to PDF Converter v2.0
        
Поддерживаемые команды:
• SIZE - размер страницы
• CLS - очистка страницы
• TEXT - текст с координатами
• BAR - черная полоса
• BARCODE - штрихкод Code128
• QRCODE - QR-код
• PRINT - команда печати

Для работы штрихкодов установите:
pip install python-barcode qrcode[pil]"""
        
        messagebox.showinfo("О программе", about_text)
        
    def install_libraries(self):
        try:
            import subprocess
            subprocess.check_call([sys.executable, "-m", "pip", "install", "python-barcode", "qrcode[pil]"])
            messagebox.showinfo("Установка", "Библиотеки успешно установлены. Перезапустите программу.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось установить библиотеки: {e}")
        
    def convert(self):
        tspl_code = self.text_area.get(1.0, tk.END)
        
        if not tspl_code.strip():
            messagebox.showwarning("Внимание", "Введите TSPL код!")
            return
        
        output_file = filedialog.asksaveasfilename(defaultextension=".pdf", 
                                                  filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
                                                  initialfile="etiketka.pdf")
        if not output_file:
            return
        
        wrap_text = self.wrap_var.get()
        wrap_width_mm = None
        if self.wrap_width_entry.get():
            try:
                wrap_width_mm = float(self.wrap_width_entry.get())
            except:
                self.log("✗ Ошибка: ширина текста должна быть числом")
                return
        
        thread = threading.Thread(target=self.run_conversion, args=(tspl_code, output_file, wrap_text, wrap_width_mm))
        thread.start()
        
    def run_conversion(self, tspl_code, output_file, wrap_text, wrap_width_mm):
        self.convert_button.config(state='disabled')
        self.preview_button.config(state='disabled')
        self.log("=" * 50)
        self.log("Начало конвертации...")
        
        try:
            converter = TSPLToPDF(output_file, wrap_text=wrap_text, wrap_width_mm=wrap_width_mm)
            converter.execute_tspl(tspl_code)
            self.log(f"✓ Конвертация завершена!")
            self.log(f"✓ PDF сохранен как: {output_file}")
            self.log(f"✓ Размер файла: {os.path.getsize(output_file) / 1024:.1f} КБ")
        except Exception as e:
            self.log(f"✗ Ошибка при конвертации: {e}")
        
        self.convert_button.config(state='normal')
        self.preview_button.config(state='normal')
        
    def preview(self):
        tspl_code = self.text_area.get(1.0, tk.END)
        
        if not tspl_code.strip():
            messagebox.showwarning("Внимание", "Введите TSPL код!")
            return
        
        temp_pdf = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
        temp_pdf.close()
        
        wrap_text = self.wrap_var.get()
        wrap_width_mm = None
        if self.wrap_width_entry.get():
            try:
                wrap_width_mm = float(self.wrap_width_entry.get())
            except:
                self.log("✗ Ошибка: ширина текста должна быть числом")
                return
        
        self.preview_button.config(state='disabled')
        self.log("Создание предпросмотра...")
        
        try:
            converter = TSPLToPDF(temp_pdf.name, wrap_text=wrap_text, wrap_width_mm=wrap_width_mm)
            converter.execute_tspl(tspl_code)
            self.log(f"✓ Предпросмотр создан")
            
            # Открываем PDF в программе по умолчанию
            if os.name == 'nt':  # Windows
                os.startfile(temp_pdf.name)
            elif os.name == 'posix':  # macOS, Linux
                subprocess.run(['open', temp_pdf.name] if sys.platform == 'darwin' else ['xdg-open', temp_pdf.name])
        except Exception as e:
            self.log(f"✗ Ошибка при создании предпросмотра: {e}")
        
        self.preview_button.config(state='normal')


def main():
    if not TKINTER_AVAILABLE:
        print("Библиотека tkinter не установлена. Запуск в консольном режиме...")
        run_console_mode()
    else:
        root = tk.Tk()
        gui = TSPLGUI(root)
        root.mainloop()


def run_console_mode():
    """Консольный режим работы"""
    print("=" * 60)
    print("TSPL to PDF Converter - Консольный режим")
    print("=" * 60)
    
    tspl_code = """SIZE 100 mm, 150 mm
CLS
TEXT 10 mm, 20 mm, 2.5, 0, 1, 1, Пример этикетки
BAR 10 mm, 40 mm, 80 mm, 2 mm
BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, TEST-12345
QRCODE 10 mm, 100 mm, 30, https://example.com/product/TEST-12345
PRINT 1"""
    
    print("Пример TSPL кода:")
    print(tspl_code)
    print("\n" + "=" * 60)
    
    use_example = input("Использовать пример кода? (y/n): ").lower().strip()
    
    if use_example != 'y':
        print("\nВведите ваш TSPL код (введите пустую строку для завершения):")
        lines = []
        while True:
            line = input()
            if line.strip() == "":
                break
            lines.append(line)
        tspl_code = "\n".join(lines)
    
    output_file = input("\nИмя выходного файла (по умолчанию: output.pdf): ").strip()
    if not output_file:
        output_file = "output.pdf"
    
    print("\nКонвертация...")
    
    try:
        converter = TSPLToPDF(output_file, wrap_text=True, wrap_width_mm=80)
        converter.execute_tspl(tspl_code)
        print(f"\n✓ Готово! Файл сохранен как: {output_file}")
    except Exception as e:
        print(f"\n✗ Ошибка: {e}")


if __name__ == "__main__":
    main()