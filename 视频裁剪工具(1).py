import cv2
import os
import tkinter as tk
from tkinter import filedialog, ttk
from PIL import Image, ImageTk
import numpy as np

class ImageCropper:    
    def __init__(self, root):
        self.root = root
        self.root.title("图片裁剪工具")
        self.image_path = ""
        self.image_folder = ""
        self.image_list = []
        self.current_image_index = -1
        self.crop_region = None  # (x1, y1, x2, y2)
        self.dragging = False
        self.start_x = 0
        self.start_y = 0
        self.label = 0
        self.log_messages = []
        self.original_frame = None
        self.display_frame = None

        # 创建UI组件
        self.create_widgets()

    def create_widgets(self):
        # 图片文件夹选择
        path_frame = ttk.Frame(self.root)
        path_frame.pack(pady=5, fill=tk.X, padx=5)
        
        ttk.Label(path_frame, text="图片文件夹:").pack(side=tk.LEFT)
        self.path_entry = ttk.Entry(path_frame, width=50)
        self.path_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        ttk.Button(path_frame, text="浏览文件夹", command=self.browse_folder).pack(side=tk.LEFT)
        ttk.Button(path_frame, text="浏览图片", command=self.browse_image).pack(side=tk.LEFT)

        # 帧显示区域
        self.canvas_frame = ttk.Frame(self.root)
        self.canvas_frame.pack(pady=5, fill=tk.BOTH, expand=True, padx=5)
        self.canvas = tk.Canvas(self.canvas_frame, bg="black")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<Configure>", lambda e: self.show_image())

        # 控制区域
        control_frame = ttk.Frame(self.root)
        control_frame.pack(pady=5, fill=tk.X, padx=5)

        # 图片导航
        ttk.Button(control_frame, text="上一张", command=self.prev_image).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="下一张", command=self.next_image).pack(side=tk.LEFT, padx=5)

        # 标签选择
        ttk.Label(control_frame, text="标签:").pack(side=tk.LEFT)
        self.label_spin = ttk.Spinbox(control_frame, from_=0, to=99, width=5, command=self.update_label)
        self.label_spin.set(0)
        self.label_spin.pack(side=tk.LEFT, padx=5)

        # 保存按钮
        ttk.Button(control_frame, text="裁剪并保存", command=self.crop_and_save).pack(side=tk.LEFT, padx=5)

        # 日志区域
        log_frame = ttk.Frame(self.root)
        log_frame.pack(pady=5, fill=tk.BOTH, expand=True, padx=5)
        ttk.Label(log_frame, text="操作日志:").pack(anchor=tk.W)
        self.log_text = tk.Text(log_frame, height=3, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.image_folder = folder
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, folder)
            self.load_image_list()
            if self.image_list:
                self.current_image_index = 0
                self.load_current_image()

    def browse_image(self):
        path = filedialog.askopenfilename(filetypes=[("图片文件", "*.jpg;*.jpeg;*.png;*.bmp")])
        if path:
            self.image_path = path
            self.image_folder = os.path.dirname(path)
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, path)
            self.load_image_list()
            # 找到当前图片在列表中的索引
            if os.path.basename(path) in [os.path.basename(p) for p in self.image_list]:
                self.current_image_index = [os.path.basename(p) for p in self.image_list].index(os.path.basename(path))
            else:
                self.image_list.append(path)
                self.current_image_index = len(self.image_list) - 1
            self.load_image()

    def load_image_list(self):
        # 加载文件夹中的所有图片
        self.image_list = []
        if not self.image_folder:
            return
        valid_extensions = ('.jpg', '.jpeg', '.png', '.bmp')
        for filename in sorted(os.listdir(self.image_folder)):
            if filename.lower().endswith(valid_extensions):
                self.image_list.append(os.path.join(self.image_folder, filename))
        self.log(f"找到 {len(self.image_list)} 张图片")

    def load_current_image(self):
        if 0 <= self.current_image_index < len(self.image_list):
            self.image_path = self.image_list[self.current_image_index]
            success = self.load_image()
            # 如果加载失败且不是最后一张图片，则尝试加载下一张
            if not success and self.current_image_index < len(self.image_list) - 1:
                self.log("尝试加载下一张图片...")
                self.current_image_index += 1
                self.load_current_image()

    def load_image(self):
        # 检查文件是否存在
        if not os.path.exists(self.image_path):
            self.log(f"图片文件不存在: {self.image_path}")
            return False
        
        # 检查文件大小
        file_size = os.path.getsize(self.image_path)
        if file_size == 0:
            self.log(f"图片文件为空: {self.image_path} (大小: {file_size}字节)")
            return False
        
        # 尝试使用OpenCV加载图片
        self.original_frame = cv2.imread(self.image_path)
        if self.original_frame is None:
            # 尝试使用PIL加载作为备选方案
            try:
                from PIL import Image
                import numpy as np
                
                with Image.open(self.image_path) as img:
                    # 转换为RGB模式确保一致性
                    img = img.convert('RGB')
                    # 转换PIL图像为OpenCV格式(numpy数组)
                    self.original_frame = np.array(img)
                    # PIL使用RGB，OpenCV使用BGR，需要转换
                    self.original_frame = cv2.cvtColor(self.original_frame, cv2.COLOR_RGB2BGR)
                
                self.log(f"OpenCV无法加载，已使用PIL成功加载: {self.image_path} (格式: {img.format}, 大小: {img.size})")
            except Exception as e:
                self.log(f"图片加载失败: {self.image_path} (错误: {str(e)}, 大小: {file_size}字节)")
                return False
        
        # 转换为RGB格式
        self.original_frame = cv2.cvtColor(self.original_frame, cv2.COLOR_BGR2RGB)
        self.display_frame = self.resize_frame(self.original_frame)
        self.show_image()
        self.log(f"加载图片成功: {os.path.basename(self.image_path)} (大小: {file_size}字节, 分辨率: {self.original_frame.shape[1]}x{self.original_frame.shape[0]}) ({self.current_image_index + 1}/{len(self.image_list)}) ")
        return True

    def show_image(self):
        if self.original_frame is None:
            return
        # 调整大小以适应画布
        self.display_frame = self.resize_frame(self.original_frame)
        self.photo = ImageTk.PhotoImage(image=Image.fromarray(self.display_frame))
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.photo, anchor=tk.NW)
        # 绘制裁剪区域
        if self.crop_region:
            x1, y1, x2, y2 = self.crop_region
            self.canvas.create_rectangle(x1, y1, x2, y2, outline="red", width=2)
        self.log(f"显示图片: {os.path.basename(self.image_path)}")

    def resize_frame(self, frame):
        # 获取画布大小
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        # 使用默认尺寸避免初始加载时画布尺寸为0
        if canvas_width == 0 or canvas_height == 0:
            canvas_width, canvas_height = 1600, 900  # 进一步增大默认画布尺寸
        # 计算缩放比例
        frame_height, frame_width = frame.shape[:2]
        ratio = min(canvas_width / frame_width, canvas_height / frame_height)
        new_width = int(frame_width * ratio)
        new_height = int(frame_height * ratio)
        return cv2.resize(frame, (new_width, new_height))

    def on_mouse_down(self, event):
        self.dragging = True
        self.start_x = event.x
        self.start_y = event.y

    def on_mouse_drag(self, event):
        if self.dragging:
            self.canvas.delete("temp_rect")
            self.canvas.create_rectangle(self.start_x, self.start_y, event.x, event.y, outline="red", width=2, tags="temp_rect")

    def on_mouse_up(self, event):
        if self.dragging:
            self.dragging = False
            self.canvas.delete("temp_rect")
            x1 = min(self.start_x, event.x)
            y1 = min(self.start_y, event.y)
            x2 = max(self.start_x, event.x)
            y2 = max(self.start_y, event.y)
            self.crop_region = (x1, y1, x2, y2)
            self.show_image()  # 重绘以显示裁剪框

    def update_label(self):
        self.label = int(self.label_spin.get())

    def prev_image(self):
        if self.image_list and self.current_image_index > 0:
            self.current_image_index -= 1
            self.load_current_image()
        else:
            self.log("已经是第一张图片")

    def next_image(self):
        if self.image_list and self.current_image_index < len(self.image_list) - 1:
            self.current_image_index += 1
            self.load_current_image()
        else:
            self.log("已经是最后一张图片")

    def crop_and_save(self):
        if not self.original_frame or self.crop_region is None:
            self.log("请先选择图片并框选裁剪区域")
            return
        
        # 获取原始帧的裁剪区域
        x1, y1, x2, y2 = self.crop_region
        # 计算原始帧与显示帧的比例
        frame_height, frame_width = self.original_frame.shape[:2]
        display_height, display_width = self.display_frame.shape[:2]
        ratio_x = frame_width / display_width
        ratio_y = frame_height / display_height
        orig_x1 = int(x1 * ratio_x)
        orig_y1 = int(y1 * ratio_y)
        orig_x2 = int(x2 * ratio_x)
        orig_y2 = int(y2 * ratio_y)
        
        # 裁剪原始帧
        cropped_frame = self.original_frame[orig_y1:orig_y2, orig_x1:orig_x2]
        
        # 创建标签文件夹
        # 使用工作区中的"处理后单数字"文件夹
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "处理后单数字")
        label_dir = os.path.join(output_dir, str(self.label))
        os.makedirs(label_dir, exist_ok=True)
        
        # 确定文件名（按顺序）
        files = [f for f in os.listdir(label_dir) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        if files:
            numbers = []
            for f in files:
                name, ext = os.path.splitext(f)
                if name.isdigit():
                    numbers.append(int(name))
            if numbers:
                next_num = max(numbers) + 1
            else:
                next_num = 1
        else:
            next_num = 1
        filename = f"{next_num}.jpg"
        save_path = os.path.join(label_dir, filename)
        
        # 保存裁剪后的图像
        # 转换回BGR格式保存
        if len(cropped_frame.shape) == 3 and cropped_frame.shape[2] == 3:
            cropped_frame = cv2.cvtColor(cropped_frame, cv2.COLOR_RGB2BGR)
        cv2.imwrite(save_path, cropped_frame)
        self.log(f"保存裁剪图像至 {save_path}")



    def log(self, message):
        self.log_messages.append(message)
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        # 只显示最后10条日志
        self.log_text.insert(tk.END, "\n".join(self.log_messages[-10:]))
        self.log_text.config(state=tk.DISABLED)

if __name__ == "__main__":
    root = tk.Tk()
    app = ImageCropper(root)
    root.geometry("1600x1100")  # 进一步增大窗口尺寸以适应更大画布
    root.mainloop()