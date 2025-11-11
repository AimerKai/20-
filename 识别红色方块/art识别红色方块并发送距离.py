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

# 距离计算参数
ACTUAL_SIZE = 12.0  # 实际物体尺寸(cm)
FOCAL_LENGTH = 0.233  # 相机焦距(cm)，原2.33mm转换为cm

send_counter = 0

while True:
    img = sensor.snapshot()

    # 寻找红色区域
    blobs = img.find_blobs([red_threshold], pixels_threshold=100, area_threshold=100)

    # 初始化变量（在使用前确保定义）
    x_coord = 0
    y_coord = 0
    reference_value = 0
    distance = 0

    if blobs:
        # 获取最大色块
        max_blob = max(blobs, key=lambda b: b.pixels())
        x, y, w, h = max_blob.rect()
        img.draw_rectangle(x, y, w, h)
        img.draw_cross(max_blob.cx(), max_blob.cy())

        # 直接使用原始值，无任何处理
        x_coord = max_blob.cx()
        y_coord = max_blob.cy()
        blob_width = max_blob.w()
        blob_height = max_blob.h()
        reference_value = max(blob_width, blob_height)  # 参考值为宽高最大值

        # 距离计算（相似三角形原理）
        if blob_height > 0:  # 避免除零错误
            distance = (ACTUAL_SIZE * FOCAL_LENGTH) / blob_height
            # 限制距离显示范围，避免极大值
            if distance > 999:
                distance = 999
            # 在图像上显示距离
            img.draw_string(x, y-10, f"D: {distance:.1f}cm", color=(255,0,0))

        print(f"检测到物体 - X: {x_coord}, Y: {y_coord}, 宽度: {blob_width}, 高度: {blob_height}, 参考值: {reference_value}, 距离: {distance:.1f}cm")

        # 根据参考值控制灯的亮灭
        if reference_value < 100:
            green.on()
            red.off()
            blue.off()
        elif 100 <= reference_value <= 200:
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
    reference_str = f"{reference_value:03d}"
    distance_str = f"{int(distance):03d}"  # 距离取整并格式化为3位字符串

    # 组帧发送：A + reference + distance + x + y + B
    send_data = f"A{reference_str}{distance_str}{x_str}{y_str}B"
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

    time.sleep(0.01)
