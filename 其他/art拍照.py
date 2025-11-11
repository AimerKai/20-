from machine import UART
import sensor, image, time, math
import os, tf
import pyb
from pyb import LED

# 初始化串口 - 使用UART2
uart = UART(2, baudrate=115200)  # 初始化串口 波特率设置为115200 TX是B12 RX是B13

# 初始化摄像头
sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.skip_frames(time = 20)
sensor.set_auto_gain(False)
sensor.set_windowing((120,68,78,71))  # 设置感兴趣区域
clock = time.clock()

red = LED(1)     # 定义一个LED1  红灯
green = LED(2)   # 定义一个LED2  绿灯
blue = LED(3)    # 定义一个LED3  蓝灯
white = LED(4)   # 定义一个LED4  照明灯

white.on()

save_img_num = 0;
while(True):
    time.sleep_ms(3000)
    while(True):
        img = sensor.snapshot()             #获取一幅图像
        #修改文件名称，准备保存
        save_img_num += 1;
        image_pat ="/sd/photo/"+str(save_img_num)+".jpg"
         #将拷贝之后的图像保存到sd卡
        print(image_pat)
        img.save(image_pat,quality=99)
