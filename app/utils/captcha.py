from PIL import Image, ImageDraw, ImageFont, ImageFilter
import random
import base64
import io
from django.conf import settings
import os

def check_code(width=120, height=30, char_length=5, font_size=28):
    code = []
    img = Image.new(mode='RGB', size=(width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img, mode='RGB')
  
    def rndChar():
        """
        生成随机字母  
        :return:
        """
        return chr(random.randint(65, 90))
  
    def rndColor():
        """
        生成随机颜色
        :return:
        """
        return (random.randint(0, 255), random.randint(10, 255), random.randint(64, 255))
  
    # 获取字体文件路径
    font_file = os.path.join(settings.BASE_DIR, 'static/fonts/Arial.ttf')
    
    # 如果字体文件不存在，使用默认的系统字体
    if not os.path.exists(font_file):
        # 尝试使用系统字体
        try:
            from matplotlib import font_manager
            fonts = font_manager.findSystemFonts(fontpaths=None, fontext='ttf')
            if fonts:
                font_file = fonts[0]
            else:
                # 如果没有找到系统字体，使用PIL默认字体
                font_file = None
        except ImportError:
            font_file = None
    
    # 写文字
    if font_file:
        font = ImageFont.truetype(font_file, font_size)
    else:
        # 使用默认字体
        font = ImageFont.load_default()
        
    for i in range(char_length):
        char = rndChar()
        code.append(char)
        h = random.randint(0, 4)
        draw.text([i * width / char_length, h], char, font=font, fill=rndColor())
  
    # 写干扰点
    for i in range(40):
        draw.point([random.randint(0, width), random.randint(0, height)], fill=rndColor())
  
    # 写干扰圆圈
    for i in range(40):
        draw.point([random.randint(0, width), random.randint(0, height)], fill=rndColor())
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.arc((x, y, x + 4, y + 4), 0, 90, fill=rndColor())
  
    # 画干扰线
    for i in range(5):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
  
        draw.line((x1, y1, x2, y2), fill=rndColor())
  
    img = img.filter(ImageFilter.EDGE_ENHANCE_MORE)
    
    # 将图片转换为base64格式，便于在网页中显示
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    img_str = base64.b64encode(buffer.getvalue()).decode()
    
    return img_str, ''.join(code) 