import sys, os, math, requests, paramiko, json, keyboard, cv2, subprocess
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from PyQt5.QtWidgets import *
from PyQt5 import QtTest
from PIL import Image, ImageDraw
import numpy as np

import ConfigReader
import NDIImageSender
import ObjectManager

start_deepracer_control_command = '''
source /opt/aws/deepracer/setup.sh
python ~/deepracer-utils/put_best_cal.py
cd ~/deepracer-utils/examples/sym_control
python closedloop_rt.py
'''

start_symbolic_control_server_command = "D:/Workspace/pFaces-SymbolicControl/ex_gb_fp/deepracer_rt/run_d_1_2_fast.bat"

config_file = "robot.cfg"
config_reader = ConfigReader.ConfigReader(config_file)

deepracer_name = "deepracer"
deepracer_password = "deepracer1234"
deepracer_ip = "192.168.1.70"
compute_module_name = "CUBLab"
compute_module_ip = "192.168.1.147"
compute_module_password = "123456"
symbolic_control_server_url = "http://192.168.1.147:12345/pFaces/REST/dictionary/DeepRacer1"
localization_server_url = "http://192.168.1.194:12345/OptiTrackRestServer"

manual_control_port = ":1234"

camera_resolution = (1280, 720) # 16:9

global render_deepracer
render_deepracer = False

default_object_sizes = {"DeepRacer":("0.25", "0.35"), "Target":("1", "1"), "Obstacle":("3.0", "0.4")}

def str2list(strList):
    return [float(i.replace(" ","")) for i in strList.split(",")]

x_lb = str2list(config_reader.get_value_string("system.states.first_symbol"))
x_ub = str2list(config_reader.get_value_string("system.states.last_symbol"))
x_eta = str2list(config_reader.get_value_string("system.states.quantizers"))

if __name__=="__main__":
    ndiImgSender = NDIImageSender.NDIImageSender(b'My_PNG', 10) # initialize Ventuz projection
    cap = cv2.VideoCapture(0,cv2.CAP_DSHOW)
    if cap.isOpened()==False: print("connection to camera device failed")
    cap.set(3,camera_resolution[0])
    cap.set(4,camera_resolution[1])
    img_background = Image.open("background.png")

SIM_WIDTH = int(config_reader.get_value_string("simulation.window_width"))
SIM_HEIGHT = int(config_reader.get_value_string("simulation.window_height"))
path_tail_length = int(config_reader.get_value_string("simulation.path_tail_length"))
draw_tail = False
path_tail = []

# run motive program
def start_motive():
    motive = subprocess.Popen("C:/Users/CUBLab/Desktop/Motive_Best_Calibration.lnk",stdout=subprocess.PIPE,shell=True)
    # motive = subprocess.Popen("C:/Users/CUBLab/Desktop/Motive_Updated_Calibration_Dimmed_1_8_2026.lnk",stdout=subprocess.PIPE,shell=True)
    return motive

# run localization server
def start_localization_server():
    localization_server = subprocess.Popen("D:/Workspace/OptiTrackRESTServer/start_admin.bat")
    return localization_server

# run ventuz
def start_ventuz():
    ventuz = subprocess.Popen("D:/Workspace/NDIRestServer/ventuz/NDIRestServerRecveiver/Presentations/NDIRestServerReceiver.vpr",stdout=subprocess.PIPE,shell=True)
    return ventuz

def start_symbolic_control_server():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(compute_module_ip,22,compute_module_name,compute_module_password)
        ssh.exec_command(start_symbolic_control_server_command)
    except Exception as e:
        print("Connection to Compute Module Unsuccessful: "+str(e))

def kill_symbolic_control_server():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(compute_module_ip,22,compute_module_name,compute_module_password)
        ssh.exec_command("taskkill /F /IM pFaces.exe")
        ssh.close()
    except Exception as e:
        print("Connection to Compute Module Unsuccessful: "+str(e))

def kill_deepracer_symbolic_control():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(deepracer_ip,22,deepracer_name,deepracer_password)
        ssh.exec_command("pkill python")
        ssh.close()
    except Exception as e:
        print("Connection to Deepracer Unsuccessful: "+str(e))

# run a command via ssh given a paramiko ssh connection
def run_ssh_command(ssh, command, verbose):
    stdin, stdout, stderr = ssh.exec_command(command)
    if verbose:
        print(command)
        print(stdout.read().decode())
        err = stderr.read().decode()
        if(err): print(err)

def get_objects():
    try:
        return json.loads(requests.get(localization_server_url).text)
    except Exception as e:
        print("unable to retrieve from localization server: "+str(e))

# function to convert a rectangle defined by (x,y) positon, (w,l) size and angle in rad to polygon coordinates
def get_polygon(x, y, w, l, angle): 
    c,s = math.cos(angle),math.sin(angle)
    coords = [(l/2.0, w/2.0), (l/2.0, -w/2.0), (-l/2.0, -w/2.0), (-l/2.0, w/2.0)]
    return [(c*x_val-s*y_val+x, s*x_val+c*y_val+y) for (x_val,y_val) in coords]

# function that returns a PIL image for projection based on location and sizes from localization server
def draw_simulation():
    global path_tail
    objects = get_objects()
    if "DeepRacer1" not in objects:
        path_tail = []
    img = img_background.copy()
    draw = ImageDraw.Draw(img)
    if objects == None: return img
    for i in range(len(objects.keys())-1,-1,-1):
        name = list(objects.keys())[i]
        if objects[name] != "untracked":
            values = objects[name].split(',')
            if len(values) != 7: continue
            x = float(values[1]); y = float(values[2]); w = float(values[6]); l = float(values[5])
            angle = 0
            color = "#00FFFF" # default color yellow
            if "DeepRacer" in name or "ObstacleCar" in name:
                if not render_deepracer: continue
                angle = (float(values[3])-math.pi/2)
                if name[-1]=="1":
                    color = "#0000EE"
                elif name[-1]=="2":
                    color = "#007CE8"
            if "Obstacle" in name:
                color = "#EE0000"
            elif "Target" in name:
                color = "#00EE00"
            [x, y] = state_world_to_arena([x, y])
            [w, l] = norm_world_to_arena([w, l])
            if name == "DeepRacer1":
                path_tail.insert(0,(x,y))
                if len(path_tail) > path_tail_length:
                    path_tail = path_tail[:path_tail_length]
                draw.polygon(get_polygon(x,y,w,l,angle), fill=color)
            elif name == "ObstacleCar":
                draw.polygon(get_polygon(x,y,w,l,angle), fill=color)
            else:
                draw.rounded_rectangle((x-l/2,y-w/2,x+l/2,y+w/2), fill=color, radius=10)
            draw.polygon(get_polygon(x,y,5,5,angle), fill="black") # draw black dot at center
    if path_tail!=[] and draw_tail:
        draw.line(path_tail, width=6, fill="#0000EE", joint="curve")
    return img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def pil2pixmap(im): # function to convert pil image to pyqt pixmap
    r, g, b, a = im.split()
    im = Image.merge("RGBA", (b, g, r, a))
    data = im.tobytes("raw", "RGBA")
    qim = QImage(data, im.size[0], im.size[1], QImage.Format_ARGB32)
    pixmap = QPixmap.fromImage(qim)
    return pixmap

def norm_world_to_arena(norm): # translate the size tuple in world units to pixels
    arena_x = (norm[0])*(SIM_WIDTH/(x_ub[0] - x_lb[0]))
    arena_y = (norm[1])*(SIM_HEIGHT/(x_ub[1] - x_lb[1]))
    return [arena_x, arena_y]

def norm_arena_to_world(norm): # translate the size tuple in pixels to world units
    world_x = (norm[0])/(SIM_WIDTH/(x_ub[0] - x_lb[0]))
    world_y = (norm[1])/(SIM_HEIGHT/(x_ub[1] - x_lb[1]))
    return [world_x, world_y]

def state_world_to_arena(state): # translate the position tuple in world units to pixels
    arena_x = (state[0] - x_lb[0] + x_eta[0]/2)*(SIM_WIDTH/(x_ub[0] - x_lb[0] + x_eta[0]))    
    arena_y = (state[1] - x_lb[1] + x_eta[1]/2)*(SIM_HEIGHT/(x_ub[1] - x_lb[1] + x_eta[1]))
    return [arena_x, arena_y]

def state_arena_to_world(state): # translate the position tuple in pixels to world units
    world_x = state[0]/(SIM_WIDTH/(x_ub[0] - x_lb[0] + x_eta[0])) + x_lb[0] - x_eta[0]/2
    world_y = state[1]/(SIM_HEIGHT/(x_ub[1] - x_lb[1] + x_eta[1])) + x_lb[1] - x_eta[1]/2
    return [world_x, world_y]

class CameraThread(QThread):
    changePixmap = pyqtSignal(QPixmap)
    def run(self):
        while True:
            status, image = cap.read()
            if status:
                image = cv2.rotate(cv2.cvtColor(cv2.resize(image,(640,360)),cv2.COLOR_BGR2RGB),cv2.cv2.ROTATE_180)
                self.changePixmap.emit(pil2pixmap(Image.fromarray(image).convert("RGBA")))

class CanvasThread(QThread):
    changePixmap = pyqtSignal(QPixmap)
    def run(self):
        while True:
            img = draw_simulation()
            img_bytes = bytes(np.array(img))
            self.changePixmap.emit(pil2pixmap(img))
            ndiImgSender.send_image(img_bytes, SIM_WIDTH, SIM_HEIGHT)

class AutoDeploy(QMainWindow): # class for main gui window
    def __init__(self):
        super().__init__()
        self.object_manager = None

        self.view_camera = True
        self.view_edit = True
        self.checked_object_type = "None"   
        self.drag_object_name = "None"

        hbox_btns = QHBoxLayout()

        self.font = QFont("Calibri",11)
        self.font_bold = QFont("Calibri",11,QFont.Bold)

        # setup menu bar
        self.menu = self.menuBar()
        # create file menu
        self.menu_file = self.menu.addMenu("File")
        
        #create 2 actions
        self.action_load_config = QAction("Load Objects Configuration")
        self.action_load_config.setShortcut("Ctrl+O")
        self.action_load_config.triggered.connect(self.load_config)
        self.action_load_config.setEnabled(False)
        self.action_load_config.setFont(self.font)

        self.action_save_config = QAction("Save Current Objects Configuration")
        self.action_save_config.setShortcut("Ctrl+S")
        self.action_save_config.triggered.connect(self.save_config)
        self.action_save_config.setEnabled(False)
        self.action_save_config.setFont(self.font)
        # add actions to file menu
        self.menu_file.addAction(self.action_load_config)
        self.menu_file.addAction(self.action_save_config)


        self.menu_edit = self.menu.addMenu("Edit")
        self.action_undo = QAction("Undo")
        self.action_undo.setShortcut("Ctrl+Z")
        self.action_undo.triggered.connect(self.undo)
        self.action_undo.setEnabled(False)
        self.action_undo.setFont(self.font)
        self.action_delete_target = QAction("Delete Added Targets")
        self.action_delete_target.triggered.connect(self.delete_target)
        self.action_delete_target.setEnabled(False)
        self.action_delete_target.setFont(self.font)
        self.action_delete_obstacle = QAction("Delete Added Obstacles")
        self.action_delete_obstacle.triggered.connect(self.delete_obstacle)
        self.action_delete_obstacle.setEnabled(False)
        self.action_delete_obstacle.setFont(self.font)
        self.action_delete_config = QAction("Delete All Added Objects")
        self.action_delete_config.triggered.connect(self.delete_config)
        self.action_delete_config.setEnabled(False)
        self.action_delete_config.setFont(self.font)
        self.menu_edit.addAction(self.action_undo)
        self.menu_edit.addSeparator()
        self.menu_edit.addAction(self.action_delete_target)
        self.menu_edit.addAction(self.action_delete_obstacle)
        self.menu_edit.addSeparator()
        self.menu_edit.addAction(self.action_delete_config)
        self.menu_view = self.menu.addMenu("View")
        self.action_toggle_camera = QAction("Toggle Camera View",self,checkable=True)
        self.action_toggle_camera.setChecked(True)
        self.action_toggle_camera.setFont(self.font)
        self.action_toggle_camera.triggered.connect(self.toggle_camera)
        self.action_toggle_edit = QAction("Toggle Edit View",self,checkable=True)
        self.action_toggle_edit.setChecked(True)
        self.action_toggle_edit.setFont(self.font)
        self.action_toggle_edit.triggered.connect(self.toggle_edit)
        self.action_toggle_tail = QAction("Toggle Tail Visibility",self,checkable=True)
        self.action_toggle_tail.setChecked(False)
        self.action_toggle_tail.setFont(self.font)
        self.action_toggle_deepracer_render = QAction("Toggle DeepRacer Rendering",self,checkable=True)
        self.action_toggle_deepracer_render.setChecked(False)
        self.action_toggle_deepracer_render.setFont(self.font)
        self.action_toggle_deepracer_render.triggered.connect(self.toggle_deepracer_render)
        self.menu_view.addAction(self.action_toggle_camera)
        self.menu_view.addAction(self.action_toggle_edit)
        self.menu_view.addSeparator()
        self.menu_view.addAction(self.action_toggle_tail)
        self.menu_view.addAction(self.action_toggle_deepracer_render)
        self.menu_help = self.menu.addMenu("Help")
        self.action_kill_symbolic_control_server = QAction("Kill Symbolic Control Server")
        self.action_kill_symbolic_control_server.triggered.connect(kill_symbolic_control_server)
        self.action_kill_symbolic_control_server.setFont(self.font)
        self.action_kill_deepracer_symbolic_control = QAction("Kill Deepracer Symbolic Control")
        self.action_kill_deepracer_symbolic_control.triggered.connect(kill_deepracer_symbolic_control)
        self.action_kill_deepracer_symbolic_control.setFont(self.font)
        self.menu_help.addAction(self.action_kill_symbolic_control_server)
        self.menu_help.addAction(self.action_kill_deepracer_symbolic_control)

        # setup buttons at the top
        self.setup_complete = False
        self.btn_env = QPushButton("Initialize Environment", self)
        self.btn_env.clicked.connect(self.start_environment)
        self.btn_env.setFont(self.font)
        self.btn_start = QPushButton("Run DeepRacer Symbolic Control", self)
        self.btn_start.clicked.connect(self.start_symbolic)
        self.btn_start.setFont(self.font)
        self.btn_start.setEnabled(False)
        self.btn_manual = QPushButton("Manual Drive", self)
        self.btn_manual.setFont(self.font)
        self.btn_manual.clicked.connect(self.start_manual_drive)

        self.btns = [self.btn_env, self.btn_start, self.btn_manual]
        
        hbox_btns.addWidget(self.btn_env)
        hbox_btns.addWidget(self.btn_start)
        hbox_btns.addWidget(self.btn_manual)

        # setup camera view
        self.camera = QLabel()
        self.camera.setAlignment(Qt.AlignCenter)
        self.thread_camera = CameraThread(self)
        self.thread_camera.changePixmap.connect(self.set_camera_image)
        self.thread_camera.start()

        # setup canvas / simulation view
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setPixmap(QPixmap("background.png"))
        self.canvas.mousePressEvent = self.canvas_press_event
        self.canvas.mouseReleaseEvent = self.canvas_release_event
        self.canvas.mouseMoveEvent = self.canvas_move_event
        self.thread_canvas = CanvasThread(self)
        self.thread_canvas.changePixmap.connect(self.set_canvas_image)

        # setup edit view
        self.hbox_edit = QHBoxLayout()

        vbox_shape = QVBoxLayout()
        self.label_object_type = QLabel("Select Object Type:")
        self.label_object_type.setFont(self.font_bold)
        self.checkbox_target = QCheckBox("Target")
        self.checkbox_target.setFont(self.font)
        self.checkbox_target.stateChanged.connect(self.edit_checked)
        self.checkbox_obstacle = QCheckBox("Obstacle")
        self.checkbox_obstacle.setFont(self.font)
        self.checkbox_obstacle.stateChanged.connect(self.edit_checked)
        vbox_shape.addWidget(self.label_object_type)
        vbox_shape.addWidget(self.checkbox_target)
        vbox_shape.addWidget(self.checkbox_obstacle)
        vbox_shape.setAlignment(Qt.AlignCenter)

        vbox_dimensions = QVBoxLayout()
        self.label_dimensions = QLabel("Dimensions: (one block is size "+str(norm_arena_to_world([600/4,0])[0])[:3]+")")
        self.label_dimensions.setFont(self.font_bold)
        vbox_dimensions_info2 = QHBoxLayout()
        self.label_dimensions_info2 = QLabel("Leave Blank for Default Sizes")
        self.label_dimensions_info2.setFont(self.font)
        self.btn_edit_clear = QPushButton("Clear")
        self.btn_edit_clear.setFont(self.font)
        self.btn_edit_clear.clicked.connect(self.clear_edit_textbox)
        vbox_dimensions_info2.addWidget(self.label_dimensions_info2)
        vbox_dimensions_info2.addStretch(1)
        vbox_dimensions_info2.addWidget(self.btn_edit_clear)
        hbox_edit_line1 = QHBoxLayout()
        self.label_width = QLabel("Horizontal Width: ")
        self.label_width.setFont(self.font)
        self.textbox_width = QLineEdit()
        self.textbox_width.setFont(self.font)
        self.textbox_width.setPlaceholderText("Enter Width")
        self.textbox_width.setValidator(QRegExpValidator(QRegExp(r'[0-9].+')))
        hbox_edit_line1.addWidget(self.label_width)
        hbox_edit_line1.addStretch(1)
        hbox_edit_line1.addWidget(self.textbox_width)
        hbox_edit_line2 = QHBoxLayout()
        self.label_height = QLabel("Vertical Height: ")
        self.label_height.setFont(self.font)
        self.textbox_height = QLineEdit()
        self.textbox_height.setFont(self.font)
        self.textbox_height.setPlaceholderText("Enter Height")
        self.textbox_height.setValidator(QRegExpValidator(QRegExp(r'[0-9].+')))
        hbox_edit_line2.addWidget(self.label_height)
        hbox_edit_line2.addStretch(1)
        hbox_edit_line2.addWidget(self.textbox_height)
        vbox_dimensions.addWidget(self.label_dimensions)
        vbox_dimensions.addLayout(vbox_dimensions_info2)
        vbox_dimensions.addLayout(hbox_edit_line1)
        vbox_dimensions.addLayout(hbox_edit_line2)
        vbox_dimensions.setAlignment(Qt.AlignCenter)

        self.hbox_edit.addStretch(1)
        self.hbox_edit.addLayout(vbox_shape,2)
        self.hbox_edit.addStretch(1)
        self.hbox_edit.addLayout(vbox_dimensions,3)
        self.hbox_edit.addStretch(1)
        self.frame_edit = QFrame()
        self.frame_edit.setLayout(self.hbox_edit)
        self.frame_edit.setEnabled(False)

        vbox_left = QVBoxLayout()
        vbox_left.addWidget(self.camera)
        vbox_left.addWidget(self.frame_edit)

        hbox_main = QHBoxLayout()
        hbox_main.addLayout(vbox_left)
        hbox_main.addWidget(self.canvas)

        self.status = self.statusBar()
        self.status.setFont(self.font)
        self.status.showMessage("Initialize Environment to Run Simulation")

        # setup window layout
        vbox = QVBoxLayout()
        vbox.addLayout(hbox_btns)
        vbox.addLayout(hbox_main)
        vbox.addWidget(self.status)

        self.setWindowTitle("AWS Deepracer Automatic Deployment")
        self.setWindowIcon(QIcon('background.png'))
        main_widget = QWidget()
        main_widget.setLayout(vbox)
        self.setCentralWidget(main_widget)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint,False) # disable maximize button
    
    @pyqtSlot(QPixmap)
    def set_camera_image(self, pixmap):
        self.camera.setPixmap(pixmap)
    
    @pyqtSlot(QPixmap)
    def set_canvas_image(self, pixmap):
        self.canvas.setPixmap(pixmap)

    def toggle_camera(self, state):
        if state:
            self.view_camera = True
            self.camera.show()
        else:
            self.view_camera = False
            self.camera.hide()
    
    def toggle_edit(self, state):
        if state:
            self.view_edit = True
            self.frame_edit.show()
        else:
            self.view_edit = False
            self.frame_edit.hide()

    def toggle_deepracer_render(self, state):
        global render_deepracer
        if state: render_deepracer = True
        else: render_deepracer = False

    def clear_edit_textbox(self):
        self.textbox_width.setText("")
        self.textbox_height.setText("")

    def edit_checked(self, state):
        checkboxes = [self.checkbox_obstacle, self.checkbox_target]
        if state == Qt.Checked:
            for checkbox in checkboxes:
                if self.sender() != checkbox:
                    checkbox.setChecked(False)
                else:
                    self.checked_object_type = checkbox.text()
                    self.status.showMessage(checkbox.text()+" selected, click on the simulation on the right to place object")
        is_all_unchecked = True
        for checkbox in checkboxes:
            if checkbox.checkState() == 2:
                is_all_unchecked = False
        if is_all_unchecked: 
            self.checked_object_type = "None"

    def start_environment(self): # function to start necessay software environments in sequence ~30s
        self.btn_env.setEnabled(False)
        self.status.showMessage("Starting Motive...")
        self.motive = start_motive()
        self.activateWindow()
        QtTest.QTest.qWait(16000)
        self.status.showMessage("Starting Ventuz...")
        self.ventuz = start_ventuz()
        self.activateWindow()
        QtTest.QTest.qWait(10000)
        self.status.showMessage("Starting Localization Server...")
        self.localization_server = start_localization_server()
        QtTest.QTest.qWait(2000)
        self.activateWindow()
        self.setup_complete = True
        self.action_load_config.setEnabled(True)
        self.action_save_config.setEnabled(True)
        self.action_undo.setEnabled(True)
        self.action_delete_target.setEnabled(True)
        self.action_delete_obstacle.setEnabled(True)
        self.action_delete_config.setEnabled(True)
        self.btn_start.setEnabled(True)
        self.frame_edit.setEnabled(True)
        self.status.showMessage("Environment Initialized")
        self.object_manager = ObjectManager.ObjectManager()
        self.thread_canvas.start()

    def load_config(self):
        self.delete_config()
        path = os.path.expanduser("~/Desktop")
        config_file = QFileDialog.getOpenFileName(self,"Open Configuration File",path,"JSON Files (*.json)")[0]
        if config_file:
            self.object_manager.loadConfig(config_file)
            self.status.showMessage("Config File Successfully Loaded")
    
    def save_config(self):
        path = os.path.expanduser("~/Desktop")
        save_filename = QFileDialog.getSaveFileName(self,"Save Configuration File",path+"/objects_config.json","JSON Files (*.json)")[0]
        if save_filename:
            objects_string = self.object_manager.getObjectsString()
            f = open(save_filename,"w")
            f.write(objects_string)
            f.close()
            self.status.showMessage("Config File Saved")
    
    def undo(self):
        self.object_manager.undo()

    def delete_target(self):
        self.object_manager.deleteByType("Target")

    def delete_obstacle(self):
        self.object_manager.deleteByType("Obstacle")

    def delete_config(self):
        self.object_manager.deleteAll()

    # start deepracer symbolic algorithms via ssh
    def start_symbolic(self):
        start_symbolic_control_server()
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        path_tail = []
        try:
            ssh.connect(deepracer_ip,22,deepracer_name,deepracer_password)
            self.btn_start.setText("Restart Deepracer Symbolic Controller")
            command = start_deepracer_control_command
            run_ssh_command(ssh, command, False)
            self.status.showMessage("Symbolic Controller Started")
        except Exception as e:
            self.status.showMessage("Connection to Deepracer Unsuccessful: "+str(e))
        

    def start_manual_drive(self):
        path_tail = []
        self.btn_manual.setEnabled(False)
        self.status.showMessage("Manual Drive Started, use arrow keys to navigate, press esc to quit")
        subprocess.Popen("python KeyboardControl.py")
        keyboard.add_hotkey("esc", self.exit_manual_drive)
    
    def exit_manual_drive(self):
        keyboard.unhook_all_hotkeys()
        self.btn_manual.setEnabled(True)
        self.status.showMessage("Manual Drive Exited")
    
    def canvas_press_event(self, event): # get object ready for mouse drag event
        if self.setup_complete:
            x = event.pos().x()
            y = event.pos().y()
            [x,y] = state_arena_to_world([x,y])
            y = -y # don't know why but works
            bounding_objects = self.object_manager.getObjectsBounding(x,y)
            if len(bounding_objects)==1 and self.checked_object_type=="None":
                self.drag_object_name = bounding_objects[0]

    def canvas_release_event(self, event): # mouse released event on canvas
        if self.setup_complete:
            self.drag_object_name = "None"
            if self.view_edit:
                x = event.pos().x()
                y = event.pos().y()
                [x,y] = state_arena_to_world([x,y])
                y = -y # again
                if self.checked_object_type != "None" and self.drag_object_name=="None":
                    if self.textbox_width.text()=="" or self.textbox_height.text()=="":
                        width, height = default_object_sizes[self.checked_object_type]
                    else:
                        width = self.textbox_width.text()
                        height = self.textbox_height.text()
                    values = ["0",str(x),str(y),"0","0",width,height]
                    self.object_manager.addObject(self.object_manager.getValidObjectName(self.checked_object_type),",".join(values))
                    self.status.showMessage(self.checked_object_type+" placed at x="+str(x)[:5]+" y="+str(y)[:5])
                    self.checked_object_type = "None"
                    self.checkbox_target.setChecked(False)
                    self.checkbox_obstacle.setChecked(False)
                    self.textbox_height.setText("")
                    self.textbox_width.setText("")
                    self.canvas.setFocus()
        self.drag_object_name = "None"
    
    def canvas_move_event(self, event): # mouse move event on canvas for moving object positions
        if self.setup_complete:
            if self.drag_object_name!="None" and self.checked_object_type=="None":
                x = event.pos().x()
                y = event.pos().y()
                [x,y] = state_arena_to_world([x,y])
                y = -y # again
                self.object_manager.updateObjectPosition(self.drag_object_name,x,y)
                self.status.showMessage(self.drag_object_name+" moved to x="+str(x)[:5]+" y="+str(y)[:5])
    
    def closeEvent(self, event):
        print("Quitting "+__file__)
        self.thread_camera.terminate()
        if self.setup_complete:
            self.thread_canvas.terminate()
            subprocess.Popen("D:/Workspace/OptiTrackRESTServer/kill_admin.bat")
            subprocess.Popen("TASKKILL /F /PID {pid} /T".format(pid=self.motive.pid))
            subprocess.Popen("TASKKILL /F /PID {pid} /T".format(pid=self.ventuz.pid))
        


if __name__ == "__main__":
    App = QApplication(sys.argv)
    window = AutoDeploy()
    window.show()
    window.setMaximumSize(window.size())
    sys.exit(App.exec())