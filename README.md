# TSPL to PDF Converter

Конвертер TSPL кода в PDF с поддержкой штрихкодов.

## Возможности

- Конвертация TSPL команд в PDF
- Поддержка русского текста (шрифт Arial)
- Автоматический перенос длинного текста
- Генерация штрихкодов Code128
- Генерация QR-кодов
- Командный и интерактивный режимы

## Установка

```bash
git clone https://github.com/zztopd/TSPLtoPDF.git
cd TSPLtoPDF
pip install -r requirements.txt

## Поддерживаемые TSPL команды
Команда	Пример	Описание
SIZE	SIZE 100 mm, 150 mm	Размер этикетки
CLS	CLS	Очистка страницы
TEXT	TEXT 10 mm, 20 mm, 3, 0, 1, 1, Текст	Текст на этикетке
BAR	BAR 10 mm, 40 mm, 80 mm, 2 mm	Черная полоса
BARCODE	BARCODE 10 mm, 60 mm, 128, 20 mm, 1, 0, 2, 2, DATA	Штрихкод Code128
QRCODE	QRCODE 10 mm, 100 mm, 30, URL	QR-код
PRINT	PRINT 1	Печать (1 копия)
