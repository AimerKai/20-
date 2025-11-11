import sensor, image, time
from machine import UART
import pyb
from pyb import LED

# 定义LED对象
white = LED(4)    # 定义控制白灯的LED对象，编号4对应白灯
red = LED(1)      # 定义控制红灯的LED对象，编号1对应红灯
green = LED(2)    # 定义控制绿灯的LED对象，编号2对应绿灯
blue = LED(3)     # 定义控制蓝灯的LED对象，编号3对应蓝灯

# 白灯常亮
white.on()

# 摄像头初始化
sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time=2000)
sensor.set_auto_gain(False)
sensor.set_auto_whitebal(False)

# 串口初始化
uart = UART(2, 115200, timeout_char=1000)

# 红色色块阈值
red_threshold = (14, 92, 17, 98, -25, 73)
# 自适应滤波器类
class AdaptiveValueFilter:
    def __init__(self, max_jump=40, alpha_fast=0.5, alpha_slow=0.05):
        self.value = 0
        self.max_jump = max_jump
        self.alpha_fast = alpha_fast
        self.alpha_slow = alpha_slow

    def update(self, new_val):
        # 限制突变（最大跳变限制）
        if abs(new_val - self.value) > self.max_jump:
            new_val = self.value + self.max_jump * (1 if new_val > self.value else -1)

        # 判断是否是平稳微调，使用慢速滤波
        if abs(new_val - self.value) > 5:
            self.value = int((1 - self.alpha_fast) * self.value + self.alpha_fast * new_val)
        else:
            self.value = int((1 - self.alpha_slow) * self.value + self.alpha_slow * new_val)

        return self.value

# 初始化滤波器
width_filter = AdaptiveValueFilter(max_jump=30)
x_filter = AdaptiveValueFilter(max_jump=20)
y_filter = AdaptiveValueFilter(max_jump=20)

send_counter = 0

while True:
    img = sensor.snapshot()

    # 寻找红色区域
    blobs = img.find_blobs([red_threshold], pixels_threshold=100, area_threshold=100)

    # 初始化变量
    blob_width = 0
    x_coord = 0
    y_coord = 0

    if blobs:
        # 获取最大色块
        max_blob = max(blobs, key=lambda b: b.pixels())
        x, y, w, h = max_blob.rect()
        img.draw_rectangle(x, y, w, h)
        img.draw_cross(max_blob.cx(), max_blob.cy())

        # 获取原始值
        raw_width = max_blob.w()
        raw_x = max_blob.cx()
        raw_y = max_blob.cy()

        # 应用滤波
        blob_width = width_filter.update(raw_width)
        x_coord = x_filter.update(raw_x)
        y_coord = y_filter.update(raw_y)

        print(f"检测到物体 - X: {x_coord}, Y: {y_coord}, 宽度: {blob_width}")

        # 根据宽度控制灯的亮灭
        if blob_width < 40:
            green.on()
            red.off()
            blue.off()
        elif 40 <= blob_width <= 90:
            blue.on()
            red.off()
            green.off()
        else:
            red.on()
            green.off()
            blue.off()
    else:
        # 未检测到方块，关闭所有灯
        red.off()
        green.off()
        blue.off()
        print("未检测到红色物体")

    # 数据格式化处理，3位数补零
    x_str = f"{x_coord:03d}"
    y_str = f"{y_coord:03d}"
    width_str = f"{blob_width:03d}"

    # 组帧发送：A + width + x + y + B
    send_data = f"A{width_str}{x_str}{y_str}B"
    print(f"准备发送数据: {send_data}")

    # 串口发送
    try:
        bytes_sent = uart.write(send_data)
        if bytes_sent:
            send_counter += 1
            print(f"已发送 {bytes_sent} 字节: {send_data}")
        else:
            print("警告: 串口写入返回None")
    except Exception as e:
        print(f"串口发送异常: {str(e)}")

    time.sleep(0.01)  # 小延迟，防止过快
