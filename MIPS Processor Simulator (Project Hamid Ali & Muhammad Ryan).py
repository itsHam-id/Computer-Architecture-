import tkinter as tk
from tkinter import filedialog, messagebox
import re

# --- 1. Global Constants and Data ---
# Map instruction names to their opcode and function codes.
# This is a simplified set for demonstration purposes.
INSTRUCTIONS = {
    # R-Type
    "add": {"op": 0, "funct": 32},
    "sub": {"op": 0, "funct": 34},
    "and": {"op": 0, "funct": 36},
    "or": {"op": 0, "funct": 37},
    "sll": {"op": 0, "funct": 0},
    "srl": {"op": 0, "funct": 2},
    "jr": {"op": 0, "funct": 8},
    # I-Type
    "addi": {"op": 8},
    "lw": {"op": 35},
    "sw": {"op": 43},
    "beq": {"op": 4},
    "bne": {"op": 5},
    # J-Type
    "j": {"op": 2},
    "jal": {"op": 3}
}

# The MIPS register names and their corresponding numbers.
REGISTERS = {
    "$zero": 0, "$at": 1, "$v0": 2, "$v1": 3,
    "$a0": 4, "$a1": 5, "$a2": 6, "$a3": 7,
    "$t0": 8, "$t1": 9, "$t2": 10, "$t3": 11,
    "$t4": 12, "$t5": 13, "$t6": 14, "$t7": 15,
    "$s0": 16, "$s1": 17, "$s2": 18, "$s3": 19,
    "$s4": 20, "$s5": 21, "$s6": 22, "$s7": 23,
    "$t8": 24, "$t9": 25, "$k0": 26, "$k1": 27,
    "$gp": 28, "$sp": 29, "$fp": 30, "$ra": 31
}

# --- 2. MIPS Simulator Logic ---
class MIPS_Simulator:
    def __init__(self, gui):
        """Initializes the simulator's state."""
        self.gui = gui
        self.registers = [0] * 32
        self.pc = 0
        self.instruction_memory = {}
        self.data_memory = {}
        self.labels = {}
        self.is_running = False
        
        # Pipeline registers to hold instructions between stages
        self.pipeline_if_id = {"instruction": None}
        self.pipeline_id_ex = {"instruction": None, "op": None, "rs": None, "rt": None, "rd": None, "imm": None}
        self.pipeline_ex_mem = {"instruction": None, "alu_result": None, "mem_write_data": None}
        self.pipeline_mem_wb = {"instruction": None, "alu_result": None, "mem_read_data": None}

    def reset(self):
        """Resets the simulator to its initial state."""
        self.registers = [0] * 32
        self.pc = 0
        self.instruction_memory = {}
        self.data_memory = {}
        self.labels = {}
        self.is_running = False
        self.pipeline_if_id = {"instruction": None}
        self.pipeline_id_ex = {"instruction": None, "op": None, "rs": None, "rt": None, "rd": None, "imm": None}
        self.pipeline_ex_mem = {"instruction": None, "alu_result": None, "mem_write_data": None}
        self.pipeline_mem_wb = {"instruction": None, "alu_result": None, "mem_read_data": None}
        self.gui.update_gui()

    def parse_assembly(self, code):
        """
        Parses assembly code, stores instructions in memory, and finds labels.
        This is a simplified parser for demonstration.
        """
        self.instruction_memory = {}
        self.labels = {}
        self.pc = 0
        
        lines = code.split('\n')
        
        # First pass: find all labels
        line_num = 0
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            if ':' in line:
                label = line.split(':')[0].strip()
                self.labels[label] = line_num
                line = line.split(':', 1)[1].strip()
            
            if line:
                line_num += 1

        # Second pass: parse instructions and store them
        current_pc = 0
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            if ':' in line:
                line = line.split(':', 1)[1].strip()
            
            if line:
                parts = re.split(r'[ ,\t()]+', line)
                instr_name = parts[0].lower()
                
                # A very basic parser. A real one would be more robust.
                if instr_name in INSTRUCTIONS:
                    self.instruction_memory[current_pc] = line
                    current_pc += 1
                
        self.pc = 0
        self.is_running = True
        self.gui.update_gui()

    def step_pipeline(self):
        """Executes one full cycle of the five-stage pipeline."""
        if not self.is_running:
            return

        # Check for pipeline hazards and stall if necessary
        # This is a simple stall for a single dependency
        if self._check_hazards():
            self.gui.update_pipeline_display("STALL")
            return
        
        # Stage 5: Write-Back (WB)
        self._wb_stage()
        # Stage 4: Memory Access (MEM)
        self._mem_stage()
        # Stage 3: Execute (EX)
        self._ex_stage()
        # Stage 2: Instruction Decode (ID)
        self._id_stage()
        # Stage 1: Instruction Fetch (IF)
        self._if_stage()
        
        self.gui.update_gui()

    def _if_stage(self):
        """Stage 1: Instruction Fetch"""
        self.pipeline_if_id["instruction"] = None
        if self.pc in self.instruction_memory:
            instruction = self.instruction_memory[self.pc]
            self.pipeline_if_id["instruction"] = instruction
            self.gui.update_pipeline_display("IF", instruction)
            self.pc += 1
        else:
            self.is_running = False
            self.gui.update_pipeline_display("IF", "No more instructions")

    def _id_stage(self):
        """
        Stage 2: Instruction Decode
        This corrected function properly handles the different argument formats
        of R-type, I-type, and J-type instructions to prevent parsing errors.
        """
        self.pipeline_id_ex = {"instruction": None, "op": None, "rs": None, "rt": None, "rd": None, "imm": None}
        
        instruction = self.pipeline_if_id["instruction"]
        if instruction:
            parts = re.split(r'[ ,\t()]+', instruction)
            instr_name = parts[0].lower()
            
            # Check for J-Type instructions (e.g., j, jal)
            if instr_name in ["j", "jal"]:
                label = parts[1]
                imm = self.labels.get(label, 0)
                op = INSTRUCTIONS[instr_name]["op"]
                self.pipeline_id_ex = {
                    "instruction": instruction, "op": op, "imm": imm
                }
            
            # Check for R-Type instructions (e.g., add, sub)
            elif "funct" in INSTRUCTIONS.get(instr_name, {}):
                rd = REGISTERS.get(parts[1], -1)
                rs = REGISTERS.get(parts[2], -1)
                rt = REGISTERS.get(parts[3], -1)
                op = INSTRUCTIONS[instr_name]["op"]
                self.pipeline_id_ex = {
                    "instruction": instruction, "op": op, "rs": rs, "rt": rt, "rd": rd
                }
            
            # Check for I-Type instructions
            elif instr_name in INSTRUCTIONS:
                op = INSTRUCTIONS[instr_name]["op"]
                # For addi, lw, and sw, the syntax is destination, source, immediate
                if instr_name in ["addi", "lw", "sw"]:
                    rt = REGISTERS.get(parts[1], -1)
                    rs = REGISTERS.get(parts[2], -1)
                    # The immediate value is the fourth part in this format.
                    imm = int(parts[3])
                    self.pipeline_id_ex = {
                        "instruction": instruction, "op": op, "rs": rs, "rt": rt, "imm": imm
                    }
                # For beq and bne, the syntax is source1, source2, label
                elif instr_name in ["beq", "bne"]:
                    rs = REGISTERS.get(parts[1], -1)
                    rt = REGISTERS.get(parts[2], -1)
                    label = parts[3]
                    imm = self.labels.get(label, 0)
                    self.pipeline_id_ex = {
                        "instruction": instruction, "op": op, "rs": rs, "rt": rt, "imm": imm
                    }
                
            self.gui.update_pipeline_display("ID", instruction)

    def _ex_stage(self):
        """Stage 3: Execute"""
        self.pipeline_ex_mem = {"instruction": None, "alu_result": None, "mem_write_data": None}
        
        instruction = self.pipeline_id_ex["instruction"]
        if instruction:
            op = self.pipeline_id_ex["op"]
            alu_result = None
            
            # Simple ALU operations
            if op == 0: # R-Type
                # This is a simplified example, a full implementation would use the funct field.
                instr_name = instruction.split()[0].lower()
                rs_val = self.registers[self.pipeline_id_ex["rs"]]
                rt_val = self.registers[self.pipeline_id_ex["rt"]]
                
                if instr_name == "add": alu_result = rs_val + rt_val
                elif instr_name == "sub": alu_result = rs_val - rt_val
            elif op == 8: # addi
                alu_result = self.registers[self.pipeline_id_ex["rs"]] + self.pipeline_id_ex["imm"]
            elif op in [4, 5]: # beq, bne
                rs_val = self.registers[self.pipeline_id_ex["rs"]]
                rt_val = self.registers[self.pipeline_id_ex["rt"]]
                if op == 4 and rs_val == rt_val: self.pc = self.pipeline_id_ex["imm"]
                if op == 5 and rs_val != rt_val: self.pc = self.pipeline_id_ex["imm"]
            elif op in [35, 43]: # lw, sw
                alu_result = self.registers[self.pipeline_id_ex["rs"]] + self.pipeline_id_ex["imm"]
                if op == 43: # sw
                    self.pipeline_ex_mem["mem_write_data"] = self.registers[self.pipeline_id_ex["rt"]]
            elif op in [2, 3]: # j, jal
                self.pc = self.pipeline_id_ex["imm"]
                if op == 3: # jal
                    self.registers[31] = self.pc + 1

            self.pipeline_ex_mem["instruction"] = instruction
            self.pipeline_ex_mem["alu_result"] = alu_result
            self.gui.update_pipeline_display("EX", instruction)
            
    def _mem_stage(self):
        """Stage 4: Memory Access"""
        self.pipeline_mem_wb = {"instruction": None, "alu_result": None, "mem_read_data": None}
        
        instruction = self.pipeline_ex_mem["instruction"]
        if instruction:
            instr_name = instruction.split()[0].lower()
            
            mem_read_data = None
            if instr_name == "lw":
                address = self.pipeline_ex_mem["alu_result"]
                mem_read_data = self.data_memory.get(address, 0)
            elif instr_name == "sw":
                address = self.pipeline_ex_mem["alu_result"]
                self.data_memory[address] = self.pipeline_ex_mem["mem_write_data"]
            
            self.pipeline_mem_wb["instruction"] = instruction
            self.pipeline_mem_wb["alu_result"] = self.pipeline_ex_mem["alu_result"]
            self.pipeline_mem_wb["mem_read_data"] = mem_read_data
            self.gui.update_pipeline_display("MEM", instruction)

    def _wb_stage(self):
        """Stage 5: Write-Back"""
        instruction = self.pipeline_mem_wb["instruction"]
        if instruction:
            parts = re.split(r'[ ,\t()]+', instruction)
            instr_name = parts[0].lower()

            if "funct" in INSTRUCTIONS[instr_name]: # R-Type
                rd_reg = REGISTERS.get(parts[1], -1)
                if rd_reg != -1 and rd_reg != 0:
                    self.registers[rd_reg] = self.pipeline_mem_wb["alu_result"]
            elif instr_name == "addi": # I-Type
                rt_reg = REGISTERS.get(parts[1], -1)
                if rt_reg != -1 and rt_reg != 0:
                    self.registers[rt_reg] = self.pipeline_mem_wb["alu_result"]
            elif instr_name == "lw":
                rt_reg = REGISTERS.get(parts[1], -1)
                if rt_reg != -1 and rt_reg != 0:
                    self.registers[rt_reg] = self.pipeline_mem_wb["mem_read_data"]

            self.gui.update_pipeline_display("WB", instruction)

    def _check_hazards(self):
        """
        Simple data hazard detection.
        Stalls if a load instruction is in MEM and the next instruction needs its result.
        """
        id_instr = self.pipeline_if_id["instruction"]
        ex_instr = self.pipeline_id_ex["instruction"]
        
        if not id_instr or not ex_instr:
            return False

        # Check for load-use hazard
        if "lw" in ex_instr:
            ex_parts = re.split(r'[ ,\t()]+', ex_instr)
            ex_rt = REGISTERS.get(ex_parts[1], -1)
            
            id_parts = re.split(r'[ ,\t()]+', id_instr)
            id_rs = REGISTERS.get(id_parts[2], -1)
            id_rt = REGISTERS.get(id_parts[3], -1)
            
            if ex_rt == id_rs or ex_rt == id_rt:
                # Hazard detected, perform a stall
                self.pipeline_ex_mem["instruction"] = None
                self.pipeline_ex_mem["alu_result"] = None
                self.pipeline_ex_mem["mem_write_data"] = None
                return True
        return False
        
# --- 3. Tkinter GUI ---
class MIPS_GUI(tk.Tk):
    def __init__(self):
        """Initializes the GUI and links to the simulator."""
        super().__init__()
        self.title("MIPS Processor Simulator")
        self.geometry("1200x800")
        
        self.simulator = MIPS_Simulator(self)
        self.create_widgets()
        self.update_gui()

    def create_widgets(self):
        """Creates and organizes all the GUI elements."""
        # Main frames
        self.main_frame = tk.Frame(self, bg="#CAF0F8")
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.top_frame = tk.Frame(self.main_frame, bg="#CAF0F8")
        self.top_frame.pack(fill=tk.X, pady=10)
        
        self.middle_frame = tk.Frame(self.main_frame, bg="#CAF0F8")
        self.middle_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.bottom_frame = tk.Frame(self.main_frame, bg="#CAF0F8")
        self.bottom_frame.pack(fill=tk.X, pady=10)

        # Top Frame: Title and Controls
        title_label = tk.Label(self.top_frame, text="MIPS Processor Simulator", font=("Inter", 24, "bold"), bg="#CAF0F8", fg="#004E89")
        title_label.pack(side=tk.LEFT, padx=20)
        
        self.control_frame = tk.Frame(self.top_frame, bg="#CAF0F8")
        self.control_frame.pack(side=tk.RIGHT, padx=20)
        
        self.load_btn = tk.Button(self.control_frame, text="Load Assembly", command=self.load_file, font=("Inter", 12), bg="#0077B6", fg="white", relief=tk.RAISED)
        self.load_btn.pack(side=tk.LEFT, padx=5)
        
        self.run_btn = tk.Button(self.control_frame, text="Run", command=lambda: self.run_simulation(), font=("Inter", 12), bg="#48CAE4", fg="#004E89", relief=tk.RAISED)
        self.run_btn.pack(side=tk.LEFT, padx=5)
        
        self.step_btn = tk.Button(self.control_frame, text="Step", command=self.step_simulation, font=("Inter", 12), bg="#CAF0F8", fg="#004E89", relief=tk.RAISED)
        self.step_btn.pack(side=tk.LEFT, padx=5)
        
        self.reset_btn = tk.Button(self.control_frame, text="Reset", command=self.reset_simulation, font=("Inter", 12), bg="#90E0EF", fg="#004E89", relief=tk.RAISED)
        self.reset_btn.pack(side=tk.LEFT, padx=5)

        # Middle Frame: Code Editor and Views
        self.code_frame = tk.LabelFrame(self.middle_frame, text="Assembly Code", font=("Inter", 14), bg="#FFFFFF", fg="#004E89", relief=tk.GROOVE)
        self.code_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        self.code_editor = tk.Text(self.code_frame, wrap=tk.NONE, font=("Courier", 12), bg="#F8F8F8")
        self.code_editor.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Sample MIPS Code for easy testing
        sample_code = """# A simple MIPS assembly program to add two numbers.
# Registers used:
# $t0: first number
# $t1: second number
# $t2: result
#
# Program starts at PC 0
main:
    addi $t0, $zero, 5     # Load 5 into $t0
    addi $t1, $zero, 7     # Load 7 into $t1
    add $t2, $t0, $t1      # Add $t0 and $t1, store in $t2 (result = 12)
    # The next two instructions demonstrate a data hazard and a stall
    addi $t3, $t2, 1       # Hazard: $t2 is not yet written back, simulator will stall
    lw $t4, 0($t3)         # Load word from memory address $t3
    sw $t4, 4($t2)         # Store word from $t4 to address $t2+4
    j exit
exit:
    # Program end
"""
        self.code_editor.insert(tk.END, sample_code)

        self.views_frame = tk.Frame(self.middle_frame, bg="#CAF0F8")
        self.views_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

        self.reg_frame = tk.LabelFrame(self.views_frame, text="Registers", font=("Inter", 14), bg="#FFFFFF", fg="#004E89", relief=tk.GROOVE)
        self.reg_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        self.reg_listbox = tk.Listbox(self.reg_frame, font=("Courier", 11), bg="#F8F8F8")
        self.reg_listbox.pack(fill=tk.BOTH, expand=True)
        
        self.mem_frame = tk.LabelFrame(self.views_frame, text="Memory", font=("Inter", 14), bg="#FFFFFF", fg="#004E89", relief=tk.GROOVE)
        self.mem_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        self.mem_listbox = tk.Listbox(self.mem_frame, font=("Courier", 11), bg="#F8F8F8")
        self.mem_listbox.pack(fill=tk.BOTH, expand=True)

        # Bottom Frame: Pipeline Visualization
        self.pipeline_frame = tk.LabelFrame(self.bottom_frame, text="Pipeline", font=("Inter", 14), bg="#FFFFFF", fg="#004E89", relief=tk.GROOVE)
        self.pipeline_frame.pack(fill=tk.X, expand=True)
        
        self.pipeline_labels = {}
        stage_names = ["IF", "ID", "EX", "MEM", "WB"]
        for i, stage in enumerate(stage_names):
            frame = tk.Frame(self.pipeline_frame, bg="#f0f8ff", relief=tk.RAISED, borderwidth=2)
            frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
            
            label_title = tk.Label(frame, text=stage, font=("Inter", 12, "bold"), bg="#f0f8ff", fg="#004E89")
            label_title.pack(pady=2)
            
            self.pipeline_labels[stage] = tk.Label(frame, text="[Empty]", font=("Courier", 10), bg="#f0f8ff", fg="#0077B6", wraplength=180)
            self.pipeline_labels[stage].pack(pady=2)
            
    def load_file(self):
        """Opens a file dialog to load an assembly file."""
        file_path = filedialog.askopenfilename(
            defaultextension=".asm",
            filetypes=[("Assembly Files", "*.asm"), ("All Files", "*.*")]
        )
        if file_path:
            with open(file_path, "r") as f:
                code = f.read()
                self.code_editor.delete("1.0", tk.END)
                self.code_editor.insert(tk.END, code)
            self.simulator.parse_assembly(code)

    def run_simulation(self):
        """Runs the simulation continuously."""
        self.is_running = True
        self.run_step()

    def run_step(self):
        """Helper for continuous run."""
        if self.is_running and self.simulator.is_running:
            self.simulator.step_pipeline()
            # Call next step after a short delay
            self.after(500, self.run_step)
        else:
            self.is_running = False
            
    def step_simulation(self):
        """Executes a single step of the simulator."""
        self.is_running = False
        self.simulator.step_pipeline()

    def reset_simulation(self):
        """Resets the simulator state."""
        self.is_running = False
        self.simulator.reset()
        
    def update_gui(self):
        """Updates all GUI displays with the current simulator state."""
        # Update PC
        self.title(f"MIPS Processor Simulator (PC: {self.simulator.pc})")
        
        # Update Registers
        self.reg_listbox.delete(0, tk.END)
        for i in range(32):
            reg_name = [name for name, num in REGISTERS.items() if num == i][0]
            self.reg_listbox.insert(tk.END, f"{i:2}: {reg_name:<5} = {self.simulator.registers[i]}")
            
        # Update Memory
        self.mem_listbox.delete(0, tk.END)
        if self.simulator.data_memory:
            for addr, val in self.simulator.data_memory.items():
                self.mem_listbox.insert(tk.END, f"Mem[{addr:3}] = {val}")

    def update_pipeline_display(self, stage, instruction):
        """Updates the visual representation of the pipeline."""
        for s, label in self.pipeline_labels.items():
            label.config(text="[Empty]", bg="#f0f8ff")
            
        if stage == "IF":
            self.pipeline_labels["IF"].config(text=instruction, bg="#d0e9f4")
        elif stage == "ID":
            self.pipeline_labels["IF"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["ID"].config(text=instruction, bg="#d0e9f4")
        elif stage == "EX":
            self.pipeline_labels["IF"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["ID"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["EX"].config(text=instruction, bg="#d0e9f4")
        elif stage == "MEM":
            self.pipeline_labels["IF"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["ID"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["EX"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["MEM"].config(text=instruction, bg="#d0e9f4")
        elif stage == "WB":
            self.pipeline_labels["IF"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["ID"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["EX"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["MEM"].config(text="[Stalled]", bg="#e7f6fc")
            self.pipeline_labels["WB"].config(text=instruction, bg="#d0e9f4")
        elif stage == "STALL":
            self.pipeline_labels["IF"].config(text="[Stall]", bg="#fce7d0")
            self.pipeline_labels["ID"].config(text=self.simulator.pipeline_if_id["instruction"], bg="#fce7d0")


if __name__ == "__main__":
    app = MIPS_GUI()
    app.mainloop()
