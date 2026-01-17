import re
import os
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


class TSPLToPDFConsole:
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


def main():
    """Консольный интерфейс"""
    print("=" * 60)
    print("TSPL to PDF Converter - Консольный режим")
    print("=" * 60)
    
    # Проверяем наличие необходимых библиотек
    if not BARCODE_AVAILABLE:
        print("⚠  Для генерации штрихкодов Code128 установите: pip install python-barcode")
    
    if not QRCODE_AVAILABLE:
        print("⚠  Для генерации QR-кодов установите: pip install qrcode[pil]")
    
    print()
    
    # Показываем пример TSPL кода
    example_tspl = """Пример TSPL кода:
----------------------------------------
SIZE 100 mm, 150 mm
CLS
TEXT 10 mm, 20 mm, 2.5, 0, 1, 1, Пример этикетки
BAR 10 mm, 40 mm, 80 mm, 2 mm
BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, TEST-12345
QRCODE 10 mm, 100 mm, 30, https://example.com/product/TEST-12345
PRINT 1
----------------------------------------"""
    
    print(example_tspl)
    print()
    
    # Выбор способа ввода
    print("Выберите способ ввода TSPL кода:")
    print("1. Использовать пример кода выше")
    print("2. Ввести код вручную")
    print("3. Загрузить из файла")
    
    choice = input("\nВаш выбор (1/2/3): ").strip()
    
    tspl_code = ""
    
    if choice == "1":
        tspl_code = """SIZE 100 mm, 150 mm
CLS
TEXT 10 mm, 20 mm, 2.5, 0, 1, 1, Пример этикетки
BAR 10 mm, 40 mm, 80 mm, 2 mm
BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, TEST-12345
QRCODE 10 mm, 100 mm, 30, https://example.com/product/TEST-12345
PRINT 1"""
        
    elif choice == "2":
        print("\nВведите TSPL код (введите пустую строку для завершения):")
        lines = []
        while True:
            line = input()
            if line.strip() == "":
                break
            lines.append(line)
        tspl_code = "\n".join(lines)
        
    elif choice == "3":
        filename = input("\nВведите путь к файлу: ").strip()
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                tspl_code = f.read()
            print(f"✓ Файл загружен: {filename}")
        except Exception as e:
            print(f"✗ Ошибка при загрузке файла: {e}")
            return
    else:
        print("✗ Неверный выбор")
        return
    
    if not tspl_code.strip():
        print("✗ TSPL код пуст")
        return
    
    # Имя выходного файла
    output_file = input("\nИмя выходного PDF файла (по умолчанию: output.pdf): ").strip()
    if not output_file:
        output_file = "output.pdf"
    
    # Настройки переноса текста
    wrap_text_input = input("\nАвтоматический перенос текста (y/n, по умолчанию: y): ").lower().strip()
    wrap_text = True if wrap_text_input in ['', 'y', 'yes', 'да'] else False
    
    wrap_width_mm = None
    if wrap_text:
        wrap_width_input = input("Максимальная ширина текста в мм (по умолчанию: 80): ").strip()
        if wrap_width_input:
            try:
                wrap_width_mm = float(wrap_width_input)
            except:
                print("⚠  Ошибка: ширина должна быть числом. Используется значение по умолчанию (80 мм)")
                wrap_width_mm = 80
    
    print("\n" + "=" * 60)
    print("Конвертация...")
    print("=" * 60)
    
    try:
        converter = TSPLToPDFConsole(output_file, wrap_text=wrap_text, wrap_width_mm=wrap_width_mm)
        converter.execute_tspl(tspl_code)
        
        file_size = os.path.getsize(output_file) / 1024
        print(f"\n✓ Конвертация успешно завершена!")
        print(f"✓ Файл сохранен как: {output_file}")
        print(f"✓ Размер файла: {file_size:.1f} КБ")
        
        # Предлагаем открыть файл
        open_file = input("\nОткрыть файл? (y/n): ").lower().strip()
        if open_file in ['y', 'yes', 'да']:
            try:
                if os.name == 'nt':  # Windows
                    os.startfile(output_file)
                elif os.name == 'posix':  # macOS, Linux
                    if sys.platform == 'darwin':
                        os.system(f'open "{output_file}"')
                    else:
                        os.system(f'xdg-open "{output_file}"')
            except Exception as e:
                print(f"⚠  Не удалось открыть файл: {e}")
        
    except Exception as e:
        print(f"\n✗ Ошибка при конвертации: {e}")
    
    print("\n" + "=" * 60)


def simple_command_line():
    """Простой режим командной строки с аргументами"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Конвертер TSPL в PDF')
    parser.add_argument('input_file', nargs='?', help='Файл с TSPL кодом')
    parser.add_argument('-o', '--output', default='output.pdf', help='Выходной PDF файл')
    parser.add_argument('-w', '--wrap', action='store_true', default=True, help='Автоматический перенос текста')
    parser.add_argument('--width', type=float, default=80, help='Максимальная ширина текста в мм')
    
    args = parser.parse_args()
    
    if args.input_file:
        # Загрузка из файла
        try:
            with open(args.input_file, 'r', encoding='utf-8') as f:
                tspl_code = f.read()
        except Exception as e:
            print(f"Ошибка при загрузке файла: {e}")
            return
    else:
        # Использование примера
        tspl_code = """SIZE 100 mm, 150 mm
CLS
TEXT 10 mm, 20 mm, 2.5, 0, 1, 1, Пример этикетки штрихкода
BAR 10 mm, 40 mm, 80 mm, 2 mm
BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, TEST-12345
QRCODE 10 mm, 100 mm, 30, https://example.com/product/TEST-12345
PRINT 1"""
    
    try:
        converter = TSPLToPDFConsole(args.output, wrap_text=args.wrap, wrap_width_mm=args.width)
        converter.execute_tspl(tspl_code)
        print(f"PDF создан: {args.output}")
    except Exception as e:
        print(f"Ошибка при конвертации: {e}")


if __name__ == "__main__":
    # Проверяем аргументы командной строки
    if len(sys.argv) > 1:
        simple_command_line()
    else:
        main()