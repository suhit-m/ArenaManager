import arcade
import math
import random
import numpy
from ConfigReader import ConfigReader

COLORS = [
    arcade.color.AMAZON, 
    arcade.color.AZURE,
    arcade.color.BITTERSWEET,
    arcade.color.BUD_GREEN,
    arcade.color.BYZANTINE,
    arcade.color.CANARY_YELLOW,
    arcade.color.CARDINAL,
    arcade.color.CHARCOAL,
    arcade.color.CHESTNUT,
    arcade.color.CORAL
]

def str2hyperrects(strHRs):
    hyperrects =[]
    str_HRs = strHRs.replace(" ", "")
    str_HRs = str_HRs.split("U")
    for str_HR in str_HRs:
        HR_lb = []
        HR_ub = []
        str_Intervals = str_HR.split("x")
        for str_Interval in str_Intervals:
            HR_elms = str_Interval.replace("[","").replace("]","").split(",")
            HR_lb.append(float(HR_elms[0]))
            HR_ub.append(float(HR_elms[1]))

        hr = HyperRect(HR_lb, HR_ub)
        hyperrects.append(hr)

    return hyperrects

def list2str(lnList):
    length = len(lnList)
    ret = ""
    for i in range(length):
        ret += str(round(lnList[i]*100)/100)
        if i<length-1:
            ret += ", "

    return ret

def str2list(strList):
    out = []
    lst = strList.split(',')
    for s in lst:
        out.append(float(s.replace(' ', "")))
    
    return out

def shift_and_add(lst, itm):
    out = lst
    lst_len = len(lst)
    
    if lst_len == 0:
        return out

    for i in range(lst_len-1):
        lst[i] = lst[i+1]
    lst[len(lst)-1] = itm

    return out

# a class to represent a hyper rectangle
class HyperRect:
    def __init__(self, lb, ub):
        self.lb = lb
        self.ub = ub

    def get_lb(self):
        return self.lb

    def get_ub(self):
        return self.ub

    def set_lb(self, lb):
        self.lb = lb

    def set_ub(self, ub):
        self.ub = ub

    def is_element(self, elem):
        found = True
        for i in range(len(elem)):
            if(elem[i] < self.lb[i] or elem[i] > self.ub[i]):
                found = False

        return found

    def get_center_element(self):
        ret = []
        for i in range(len(self.lb)):
            c = (self.lb[i] + self.ub[i])/2.0
            ret.append(c)
        return ret

    def get_random_element(self):
        ret = []
        for i in range(len(self.lb)):
            r = random.uniform(self.lb[i], self.ub[i])
            ret.append(r)
        return ret  

# a class to represent a symbolic model
class SymbolicModel:
    def __init__(self, filename, x_symbols, u_symbols):
        self.filename = filename
        self.x_symbols = x_symbols 
        self.u_symbols = u_symbols
        self.xu_symbols = x_symbols*u_symbols
        self.xu_HR = [None] * self.xu_symbols
        
        self.load_model()

    def load_model(self):
        model_file = open(self.filename, 'r')
        model_lines = model_file.readlines()
        for line in model_lines:
            head_splitted = line.split('=>')
            xu_info = head_splitted[0].replace(" ","").replace("[","").replace("]","")
            hr_info = head_splitted[1].replace(" ","")
            
            x = int(xu_info.split(',')[0].replace("x_",""))
            u = int(xu_info.split(',')[1].replace("u_",""))
            hr = str2hyperrects(hr_info)[0]

            if(x >= self.x_symbols or u >= self.u_symbols):
                print("SymModel.load_model:: for x=" + str(x) + "/" + str(self.x_symbols) + ", u=" + str(u) + "/"+str(self.u_symbols)+": Invalid index for line: " + line.replace("\n",""))

            self.xu_HR[u + x*self.u_symbols] = hr

    def get_HR(self, x, u):
        return self.xu_HR[u + x*self.u_symbols]

# a class to represent a machine transition
class MachineTransition:
    def __init__(self, next_state, input_value, output_values):
        self.next_state = next_state 
        self.input_value = input_value
        self.output_values = output_values
    
    def get_next_state(self):
        return self.next_state

    def get_input_value(self):
        return self.input_value

    def get_output_values(self):
        return self.output_values

# a class to load the mealy/moore machine from a file and maintain it
class Machine:
    def __init__(self, filename):
        self.filename = filename
        self.semantic = 'undefined'
        self.transitions = []
        self.state_labels = []
        self.state_label_bits = -1
        self.state_label_accumulated_bits = []
        self.n_states = 0
        self.state_transitions = []
        self.load_machine(filename)

    def load_machine(self, filename):
        machine_file = open(filename, 'r')
        machine_lines = machine_file.readlines()
        self.state_transitions = []
        for line in machine_lines:
            head_data = line.split(':')
            head = head_data[0].strip()
            data = head_data[1].strip().replace('{','').replace('}','')

            if head == 'semantic':
                self.semantic = data

            elif head == 'states':
                self.n_states = int(data)
                for s in range(self.n_states):
                    self.transitions.append([])

            elif head == 'state_transitions':
                tmp_list = data.split(',')
                for elm in tmp_list:
                    if elm != '':
                        self.state_transitions.append(int(elm))

                for s in range(self.n_states):
                    for t in range(int(self.state_transitions[s])):
                        self.transitions[s].append([])

            elif head == 'state_labels':
                self.state_labels = data.split(',')

            elif head == 'state_label_accumulated_bits':
                tmp_list = data.split(',')
                for elm in tmp_list:
                    if elm != '':
                        self.state_label_accumulated_bits.append(int(elm))

            elif head == 'state_label_bits':
                self.state_label_bits = int(data)

            else:
                cleaned = head.replace('trans_', '')
                s = int(cleaned.split('_')[0])
                t = int(cleaned.split('_')[1])

                data_list = data.split(';')
                next_state = int(data_list[0])
                input_value = int(data_list[1])
                
                output_values = []
                tmp_list = data_list[2].replace('[','').replace(']','').split(',')
                for elm in tmp_list:
                    if elm != '':
                        output_values.append(int(elm))                

                trans = MachineTransition(next_state, input_value, output_values)
                self.transitions[s][t] = trans

    def get_state_stansitions(self, machine_state):
        return self.transitions[machine_state]

# a class to simulate a controller
# it maintains the current state of the machine and update it
# after each request for a new control output
class Controller:
    def __init__(self, filename, verbose = False):
        self.machine = Machine(filename)
        self.machine_state = 0
        self.verbose = verbose

    def get_control_actions(self, model_state):
        old_state = self.machine_state
        current_transitions = self.machine.get_state_stansitions(self.machine_state)
        for trans in current_transitions:
            if trans.get_input_value() == model_state:
                self.machine_state = trans.get_next_state()
                ret = trans.get_output_values()
                if self.verbose:
                    print('Controller: q: ' + str(old_state) + ', x_in: ' + str(model_state) + ', u_out: ' + str(ret) + ', q_post: ' + str(self.machine_state))
                return ret 

        raise Exception('Failed to find a control action for x=' + str(model_state) + '!')

# s class to represnet quantizers
class Quantizer:
    def __init__(self, x_lb, x_eta, x_ub):
        self.x_lb = numpy.float32(x_lb)
        self.x_eta = numpy.float32(x_eta)
        self.x_ub = numpy.float32(x_ub)
        self.x_dim = len(x_eta)
        self.x_widths = [0]*self.x_dim
        self.num_symbols = 1

        for i in range(self.x_dim):
            tmp = numpy.floor((self.x_ub[i]-self.x_lb[i])/self.x_eta[i])+1
            self.x_widths[i]  = int(tmp)
            self.num_symbols = self.num_symbols * self.x_widths[i]

    def flat_to_conc(self, flat_val):
        fltInitial = flat_val

        ret = [0.0]*self.x_dim
        for i in range(self.x_dim):
            fltCurrent = fltInitial

            fltVolume = 1
            for k in range(i):
                fltTmp = self.x_widths[k]
                fltVolume = fltVolume*fltTmp

            fltCurrent = int(fltCurrent / fltVolume)
            fltTmp = self.x_widths[i]
            fltCurrent = int(fltCurrent%fltTmp)

            ret[i] = float(self.x_lb[i] + self.x_eta[i]*fltCurrent)

            fltCurrent = fltCurrent * fltVolume
            fltInitial = fltInitial - fltCurrent

        return ret

    def conc_to_flat(self, x_c):
        x_sym = [0.0]*self.x_dim
        x_conc = numpy.float32(x_c)

        for i in range(self.x_dim):
            x_sym[i] = int(numpy.floor((x_conc[i] - self.x_lb[i] + self.x_eta[i]/numpy.float32(2.0))/self.x_eta[i]))

        
        x_flat = 0
        for i in range(self.x_dim):
            fltTmpVolume = 1

            for j in range(i):
                fltTmpVolume *= self.x_widths[j]

            fltTmp = x_sym[i]
            fltTmp *= fltTmpVolume
            x_flat += fltTmp

        return x_flat

    def get_widths(self):
        return self.x_widths

    def get_num_symbols(self):
        return self.num_symbols

# a class for Runge-Kutta solver
class RungeKuttaSolver:
    def __init__(self, dynamics, n_int):
        self.dynamics = dynamics
        self.n_int = n_int

    def RK4(self, x, u, tau):
        h = tau/self.n_int
        k = [[],[],[],[]]
        x_dim = len(x)
        tmp = [0.0]*x_dim
        x_post = x

        for _ in range(self.n_int):
            k[0] = self.dynamics(x,u)
            for i in range(x_dim):
                tmp[i] = x[i] + h/2.0*k[0][i]

            k[1] = self.dynamics(tmp, u)
            for i in range(x_dim):
                tmp[i] = x[i] + h/2.0*k[1][i]

            k[2] = self.dynamics(tmp, u)
            for i in range(x_dim):
                tmp[i] = x[i] + h*k[2][i]

            k[3] = self.dynamics(tmp, u)
            for i in range(x_dim):
                x_post[i] = x[i] + (h/6.0)*(k[0][i] + 2.0*k[1][i] + 2.0*k[2][i] + k[3][i])
        
        return x_post

# a class for the 2d-simulator
class ArenaSimulator(arcade.Window):

    def __init__(self, sys_dynamics_func, config_file, after_draw=None, after_post=None):

        # load the configurations
        print('Loading the configuration from ' + config_file + ' ...')
        self.load_configs(config_file)


        # local storage of callback functions
        # disable in online mode
        if (self.mode != "online"):
            self.sys_dynamics = sys_dynamics_func
            self.after_post = after_post

            if self.use_ODE:
                self.ode = RungeKuttaSolver(self.sys_dynamics, 5)

        self.after_draw = after_draw
        

        # # load the configurations
        # print('Loading the configuration from ' + config_file + ' ...')
        # self.load_configs(config_file)

        # create a symbolic model if needed
        if(self.use_model_dump):
            print('Loading the symbolic model from ' + self.model_dump_file + ' (may take long time) ...')
            self.sym_model = SymbolicModel(self.model_dump_file, self.qnt_x.get_num_symbols(), self.qnt_u.get_num_symbols())

        # create the controller object
        # disable in online mode
        if (self.mode != "online"):
            print('Loading the controller from ' + self.controller_file + ' ...')
            self.controller = Controller(self.controller_file)

        # initialize the arcade thing
        print('Initializing the Arcade simulation ...')
        super().__init__(self.SCREEN_WIDTH, self.SCREEN_HEIGHT, "Omega2dSimulator: " + self.title)
        
        # crete the system sprite
        # disable in online mode
        self.last_action_symbol = -1
        if (self.mode != "online"):
            self.system = arcade.Sprite(self.model_image, self.model_image_scale)
            self.last_action = [0.0]*len(self.x_lb)

        # set system's initial state in arrena
        # disable in online mode
        if (self.mode != "online"):
            x_0_arena = self.translate_sys_to_arena(self.x_0)
            self.system.center_x = x_0_arena[0]
            self.system.center_y = x_0_arena[1]
            if len(self.x_lb) >= 3 and self.visualize_3rd_dim:
                self.system.angle =  x_0_arena[2]

        # prepare for simulation
        # disable in online mode
        self.sys_state = self.x_0
        if (self.mode != "online"):
            self.sys_status = "stopped"
        else:
            self.sys_status = "disabled"

        self.initial_delay = 100
        self.time_elapsed = 0.0
        self.avg_delta = 0.0
        self.total_sim_time = 0.0
        arcade.set_background_color(arcade.color.WHITE)
        self.path_tail = [None]*self.path_tail_length

    def load_configs(self, config_file):
        # load some values form the config file
        self.config_reader = ConfigReader(config_file)
        self.x_lb = str2list(self.config_reader.get_value_string("system.states.first_symbol"))
        self.x_ub = str2list(self.config_reader.get_value_string("system.states.last_symbol"))
        self.x_eta = str2list(self.config_reader.get_value_string("system.states.quantizers"))
        self.mode = self.config_reader.get_value_string("simulation.mode")

        # disable in online mode
        if (self.mode != "online"):
            self.u_lb = str2list(self.config_reader.get_value_string("system.controls.first_symbol"))
            self.u_ub = str2list(self.config_reader.get_value_string("system.controls.last_symbol"))
            self.u_eta = str2list(self.config_reader.get_value_string("system.controls.quantizers"))
            self.specs_formula = self.config_reader.get_value_string("specifications.ltl_formula")
            self.X_initial = self.config_reader.get_value_string("system.states.initial_set")
            self.X_initial_HR = str2hyperrects(self.X_initial)[0]

        self.SCREEN_WIDTH = int(self.config_reader.get_value_string("simulation.window_width"))
        self.SCREEN_HEIGHT = int(self.config_reader.get_value_string("simulation.window_height"))
        self.title = self.config_reader.get_value_string("simulation.widow_title")
        
        # disable in online mode
        if (self.mode != "online"):
            self.step_time = float(self.config_reader.get_value_string("system.dynamics.step_time"))
            self.skip_aps = self.config_reader.get_value_string("simulation.skip_APs").replace(" ", "").split(",")
            self.visualize_3rd_dim = ( "true" == self.config_reader.get_value_string("simulation.visualize_3rdDim"))
            self.model_image = self.config_reader.get_value_string("simulation.system_image")
            self.model_image_scale = float(self.config_reader.get_value_string("simulation.system_image_scale"))
            self.controller_file = self.config_reader.get_value_string("simulation.controller_file")
            self.use_ODE = ( "false" == self.config_reader.get_value_string("simulation.use_ode"))
            self.should_print_info = ( "true" == self.config_reader.get_value_string("simulation.print_info"))
            self.use_sys_dyn = True
        else:
            self.skip_aps = ""
            self.visualize_3rd_dim = False
            self.model_image = ""
            self.model_image_scale = 1.0
            self.controller_file = ""
            self.use_ODE = False
            self.should_print_info = False
            self.use_sys_dyn = False

        self.draw_grid = not ("false" == self.config_reader.get_value_string("simulation.draw_grid"))
        self.draw_markers =  not ("false" == self.config_reader.get_value_string("simulation.draw_markers"))
        

        # disable in online mode
        if (self.mode != "online"):
            strTmp = self.config_reader.get_value_string("simulation.path_tail_length")
            if strTmp == "" or strTmp == None:
                self.path_tail_length = 0
            else:    
                self.path_tail_length = int(strTmp)

            # disable in online mode
            self.model_dump_file = self.config_reader.get_value_string("simulation.model_dump_file")
            if(self.model_dump_file == "" or self.model_dump_file == None):
                self.use_model_dump = False
            else:      
                self.use_model_dump = True

            # disable in online mode
            self.x_0_str = self.config_reader.get_value_string("simulation.initial_state")
            if self.x_0_str == "center":
                self.x_0 = self.X_initial_HR.get_center_element()
            elif self.x_0_str == "random":
                self.x_0 = self.X_initial_HR.get_random_element()
            else:
                self.x_0 = str2list(self.x_0_str)

            # disable in online mode
            
            self.qnt_u = Quantizer(self.u_lb, self.u_eta, self.u_ub)
            
        else:
            self.use_model_dump = False
            self.path_tail_length = 0
            self.x_0 = [0.0]*len(self.x_lb)

        self.qnt_x = Quantizer(self.x_lb, self.x_eta, self.x_ub)

        # configs for the arena
        self.PADDING = 0
        self.ZERO_BASE_X = self.PADDING
        self.ZERO_BASE_Y = self.PADDING
        self.X_GRID = (self.SCREEN_WIDTH-2*self.PADDING)/self.qnt_x.get_widths()[0]
        self.Y_GRID = (self.SCREEN_HEIGHT-2*self.PADDING)/self.qnt_x.get_widths()[1]
        self.ARENA_WIDTH = (self.qnt_x.get_widths()[0])*self.X_GRID
        self.ARENA_HIGHT = (self.qnt_x.get_widths()[1])*self.Y_GRID
        self.X_SCALE_FACTOR = self.ARENA_WIDTH/(self.x_ub[0] - self.x_lb[0] + self.x_eta[0])
        self.Y_SCALE_FACTOR = self.ARENA_HIGHT/(self.x_ub[1] - self.x_lb[1] + self.x_eta[1])
        self.Z_SCALE_FACTOR = 180.0/math.pi # from rad to deg   
        self.arena_mdl_lb = self.translate_sys_to_arena(self.x_lb)
        self.arena_mdl_ub = self.translate_sys_to_arena(self.x_ub)     


        # others: subsets
        self.subset_names = self.config_reader.get_value_string("system.states.subsets.names").replace(" ","").split(",")
        self.subset_HRs = []
        for subset_name in self.subset_names:
            skip = False
            for skip_ap in self.skip_aps:
                if skip_ap == subset_name:
                    skip = True
            if skip:
                continue
            subset_str = self.config_reader.get_value_string("system.states.subsets.mapping_" + subset_name)
            if subset_str  == '':
                continue
            HRs = str2hyperrects(subset_str)
            HRs_modified = []
            for HR in HRs:
                conc_lb = HR.get_lb()
                conc_ub = HR.get_ub()

                for i in range(len(self.x_lb)):
                    if conc_lb[i] < self.x_lb[i]:
                        conc_lb[i] = self.x_lb[i] - self.x_eta[i]/2
                    if conc_ub[i] > self.x_ub[i]:
                        conc_ub[i] = self.x_ub[i] + self.x_eta[i]/2

                lb = self.translate_sys_to_arena(conc_lb)
                ub = self.translate_sys_to_arena(conc_ub)

                HR.set_lb(lb)
                HR.set_ub(ub)
                HRs_modified.append(HR)

            self.subset_HRs.append(HRs_modified)
        
    def draw_subsets(self):
        idx = 0
        for subset_hyperrects in self.subset_HRs:
            for HR in subset_hyperrects:
                lb = HR.get_lb()
                ub = HR.get_ub()
                width = ub[0] - lb[0]
                hight = ub[1] - lb[1]
                arcade.draw_rectangle_filled(lb[0] + width/2, lb[1] + hight/2, width, hight, COLORS[idx % len(COLORS)])
                arcade.draw_text(self.subset_names[idx], lb[0] + 5, lb[1] + 5, arcade.color.BLACK, 16)

            idx += 1
            

        pass

    def draw_arena(self):
        
        # Draw the background
        arcade.draw_rectangle_filled(self.ZERO_BASE_X + self.ARENA_WIDTH/2, self.ZERO_BASE_Y + self.ARENA_HIGHT/2, self.ARENA_WIDTH, self.ARENA_HIGHT, arcade.color.LIGHT_GRAY)
        
        # Draw the subsets
        self.draw_subsets()
        
        # draw grid
        if (self.draw_grid):
            num_x_lines = self.qnt_x.get_widths()[0] + 1
            for i in range(num_x_lines):
                arcade.draw_line(self.ZERO_BASE_X+i*self.X_GRID, self.ZERO_BASE_Y, self.ZERO_BASE_X+i*self.X_GRID, self.ZERO_BASE_Y+self.ARENA_HIGHT, arcade.color.BLACK)
            num_y_lines = self.qnt_x.get_widths()[1] + 1
            for i in range(num_y_lines):
                arcade.draw_line(self.ZERO_BASE_X, self.ZERO_BASE_Y+i*self.Y_GRID, self.ZERO_BASE_X+self.ARENA_WIDTH, self.ZERO_BASE_Y+i*self.Y_GRID, arcade.color.BLACK)        

        # info
        # arcade.draw_text("Spec.: " + self.specs_formula, self.ZERO_BASE_X, self.ZERO_BASE_Y + self.ARENA_HIGHT + 15, arcade.color.BLACK, 12)
        
        # draw lb/ub markers
        if (self.draw_markers):
            arcade.draw_rectangle_filled(self.arena_mdl_lb[0], self.arena_mdl_lb[1], 5, 5, arcade.color.BLUE)
            arcade.draw_rectangle_filled(self.arena_mdl_ub[0], self.arena_mdl_ub[1], 5, 5, arcade.color.BLUE)
            arcade.draw_text("x_first", self.arena_mdl_lb[0] - 15, self.arena_mdl_lb[1] - 17, arcade.color.BLACK, 14)
            arcade.draw_text("x_last", self.arena_mdl_ub[0] - 15, self.arena_mdl_ub[1] - 17, arcade.color.BLACK, 14)

    def start(self):
        arcade.run()

    def get_current_symbol(self):
        return self.qnt_x.conc_to_flat(self.sys_state)
    
    def print_info(self):
        txt  = "Status: " + self.sys_status
        txt += " | Time (sec.): " + str(round(self.time_elapsed))
        if (self.avg_delta != 0.0):
            txt += " | FPS: " + str(round(1/self.avg_delta))
        txt += "\nState: x_" + str(self.get_current_symbol()) + " = (" + list2str(self.sys_state) + ")"
        txt += " | Control action: "
        
        if self.last_action_symbol == -1:
            txt += "not_issued"
        else:
            txt += "u_" + str(self.last_action_symbol) + " (" + list2str(self.last_action) + ")"

        arcade.draw_text(txt, self.ZERO_BASE_X, self.ZERO_BASE_Y - 35, arcade.color.BLACK, 10)

    def on_draw(self):
        arcade.start_render()
        self.draw_arena()

        # disable in online mode
        if (self.mode != "online"):
            self.system.draw()

        # from print_info
        if self.should_print_info:
            self.print_info()

        # draw tail
        for line in self.path_tail:
            if line != None:
                arcade.draw_line(line[0][0], line[0][1], line[1][0], line[1][1], arcade.color.BLUE)

        if self.after_draw is not None:
            self.after_draw(arcade)

    def translate_sys_to_arena(self, state):
        arena_x = self.ZERO_BASE_X + (state[0] - self.x_lb[0] + self.x_eta[0]/2)*self.X_SCALE_FACTOR
        arena_y = self.ZERO_BASE_Y + (state[1] - self.x_lb[1] + self.x_eta[1]/2)*self.Y_SCALE_FACTOR
        if len(state) >= 3:
            arena_t = state[2]*self.Z_SCALE_FACTOR
            return [arena_x, arena_y, arena_t]
        else:
            return [arena_x, arena_y]

    def update_system(self):
        if self.sys_status == "stopped":
            sym_state = self.get_current_symbol()
            actions_list = self.controller.get_control_actions(sym_state)
            self.last_action_symbol = actions_list[0]
            self.last_action = self.qnt_u.flat_to_conc(self.last_action_symbol)
            self.sub_steps = 0
            self.sys_state_step_0 = self.sys_state[:]
            self.steps_in_tau = math.floor(self.step_time/self.avg_delta) - 1
            self.sys_status = "moving"

        # solve the ode for one delta
        if (self.use_sys_dyn == "true"):
            if self.use_ODE:
                sim_time = self.avg_delta
                if self.sub_steps == 0:
                    self.total_sim_time = 0.0
                    left_time = self.step_time - self.steps_in_tau*self.avg_delta
                    sim_time += left_time

                if self.sub_steps == self.steps_in_tau:
                    sim_time = self.step_time - self.total_sim_time

                if sim_time > 0:
                    self.sys_state = self.ode.RK4(self.sys_state, self.last_action, sim_time)
                    self.total_sim_time += sim_time
                if self.sub_steps == 0:
                    self.sys_state = self.sys_dynamics(self.sys_state, self.last_action)

            if self.after_post is not None:
                self.sys_state = self.after_post(self.sys_state)

        # increment the sub-step
        self.sub_steps += 1

        # check the post state against the one stored in the model
        if self.use_model_dump:
            if self.last_action_symbol != -1 and self.sub_steps >= self.steps_in_tau:
                x_flat = self.qnt_x.conc_to_flat(self.sys_state_step_0)
                u_flat = self.last_action_symbol
                x_post_HR = self.sym_model.get_HR(x_flat, u_flat)
                
                if not x_post_HR.is_element(self.sys_state):
                    print("Warning: Simulation is unstable due to variations in CPU load causing FPS to affect exact step-time OR the supplied dynamics does not conform with the constructed symbolic model (please double-check!) for x_flat=" + str(x_flat) + ", u_flat=" + str(u_flat) + ". Dynamics report x_post=" + str(self.sys_state) + " which is not inside the post_HR=(lb:" + str(x_post_HR.get_lb()) + ",ub:" + str(x_post_HR.get_ub()) + "). As a repair measure, x_post will be replaced with a value inside post_HR.")
                    self.sys_state = x_post_HR.get_center_element()


        # add to tail
        if self.sub_steps >= self.steps_in_tau:
            start_arena = self.translate_sys_to_arena(self.sys_state_step_0)
            end_arena = self.translate_sys_to_arena(self.sys_state)
            self.path_tail = shift_and_add(self.path_tail,[start_arena,end_arena])

        # set state
        state_arena = self.translate_sys_to_arena(self.sys_state)
        self.system.center_x = state_arena[0]
        self.system.center_y = state_arena[1]
        if len(self.sys_state) >= 3 and self.visualize_3rd_dim:
            self.system.angle = state_arena[2]

        # if number of delta_steps_in_tau is reached, time to stop
        # and wait for new input
        if self.sub_steps >= self.steps_in_tau:
            self.sys_status = "stopped"

    def update(self, delta_time):

        # disable in online mode
        if (self.mode != "online"):
            if self.avg_delta == 0.0 or self.initial_delay > 0:
                if self.avg_delta == 0.0:
                    self.avg_delta = delta_time
                self.initial_delay -= 1
            else:
                self.update_system()
            self.time_elapsed += delta_time
            self.avg_delta = (self.avg_delta + delta_time)/2.0
