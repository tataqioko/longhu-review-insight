from PIL import Image, ImageDraw

# 创建一个简单的图标
img = Image.new('RGB', (256, 256), color=(99, 102, 241))  # 蓝紫色背景
draw = ImageDraw.Draw(img)

# 绘制一个简单的图形
draw.rectangle([64, 64, 192, 192], fill=(255, 255, 255), outline=(255, 255, 255), width=10)

# 保存为 PNG
img.save('icon.png')

# 保存为 ICO (多个尺寸)
sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
images = []
for size in sizes:
    resized = img.resize(size, Image.Resampling.LANCZOS)
    images.append(resized)

images[0].save('icon.ico', format='ICO', sizes=[(img.width, img.height) for img in images], append_images=images[1:])
print("✅ 图标创建完成: icon.ico 和 icon.png")
