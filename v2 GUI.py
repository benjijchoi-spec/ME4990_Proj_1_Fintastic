import tkinter as tk
from tkinter import ttk, messagebox, Toplevel
from Project_1_Code import StraightFin, PinFin, AnnularFin


class FinOptimizerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Thermal Fin Design Optimizer")
        self.root.geometry("720x600")
        self.root.configure(bg="#f5f5f5")
        self.main_menu()

    def main_menu(self):
        self.clear_frame()
        tk.Label(self.root, text="Extended Surface Fin Design Optimizer",
                 font=("Segoe UI", 20, "bold"), bg="#f5f5f5").pack(pady=30)

        desc = "Select one of the three fin categories below.\nEach represents distinct boundary conditions and geometry."
        tk.Label(self.root, text=desc, bg="#f5f5f5", font=("Segoe UI", 11)).pack(pady=10)

        frame = tk.Frame(self.root, bg="#f5f5f5")
        frame.pack(pady=30)

        ttk.Button(frame, text="Straight Fin",
                   command=lambda: self.load_input_page("straight"), width=20).grid(row=0, column=0, padx=10, pady=15)
        ttk.Button(frame, text="Pin Fin",
                   command=lambda: self.load_input_page("pin"), width=20).grid(row=0, column=1, padx=10, pady=15)
        ttk.Button(frame, text="Annular Fin",
                   command=lambda: self.load_input_page("annular"), width=20).grid(row=0, column=2, padx=10, pady=15)

    def load_input_page(self, fin_type):
        self.clear_frame()
        self.fin_type = fin_type

        title_map = {
            "straight": "Straight Fin (Rectangular Cross Section)",
            "pin": "Pin Fin (Cylindrical Cross Section)",
            "annular": "Annular Fin (Circular Geometry)"
        }
        tk.Label(self.root, text=title_map[fin_type], font=("Segoe UI", 18, "bold"), bg="#f5f5f5").pack(pady=20)

        form = tk.Frame(self.root, bg="#f5f5f5")
        form.pack()
        self.entries = {}

        def make_entry(label, row, default=""):
            tk.Label(form, text=label, bg="#f5f5f5", font=("Segoe UI", 11)).grid(row=row, column=0, sticky="e", padx=10, pady=5)
            entry = ttk.Entry(form)
            entry.grid(row=row, column=1, pady=5)
            entry.insert(0, str(default))
            self.entries[label] = entry

        # Common inputs
        make_entry("Base Temperature [°C]", 0)
        make_entry("Ambient Temperature [°C]", 1, 25)
        make_entry("Maximum Allowable Temperature [°C]", 2)
        make_entry("Fluid Velocity [m/s]", 3)
        make_entry("Ambient Pressure [Pa]", 4, 101325)

        # Geometry
        if fin_type in ("straight", "pin"):
            make_entry("Max Attachment Width [m]", 5)
            make_entry("Max Attachment Height [m]", 6)
        elif fin_type == "annular":
            make_entry("Inner Radius [m]", 5)
            make_entry("Max Outer Radius [m]", 6)
            make_entry("Max Height [m]", 7)

        # Dropdowns
        row_next = 8 if fin_type == "annular" else 7
        tk.Label(form, text="Fluid Type", bg="#f5f5f5").grid(row=row_next, column=0, sticky="e", padx=10, pady=5)
        self.fluid_var = tk.StringVar(value="air")
        ttk.Combobox(form, textvariable=self.fluid_var, values=["air", "water", "coolant"], width=18).grid(row=row_next, column=1, pady=5)

        tk.Label(form, text="Fin Material", bg="#f5f5f5").grid(row=row_next + 1, column=0, sticky="e", padx=10, pady=5)
        self.material_var = tk.StringVar(value="aluminum")
        ttk.Combobox(form, textvariable=self.material_var, values=["aluminum", "copper", "steel", "brass"], width=18).grid(row=row_next + 1, column=1, pady=5)

        ttk.Button(form, text="Custom Fluid Properties", command=self.custom_fluid_popup).grid(
            row=row_next + 2, column=1, pady=10)

        btn_frame = tk.Frame(self.root, bg="#f5f5f5")
        btn_frame.pack(pady=25)
        ttk.Button(btn_frame, text="Back", command=self.main_menu).grid(row=0, column=0, padx=15)
        ttk.Button(btn_frame, text="Calculate", command=self.calculate).grid(row=0, column=1, padx=15)

    def custom_fluid_popup(self):
        popup = Toplevel(self.root)
        popup.title("Custom Fluid Properties")
        popup.geometry("400x250")
        popup.config(bg="#f5f5f5")

        self.custom_fluid = {}

        def make_field(name, row):
            tk.Label(popup, text=name, bg="#f5f5f5").grid(row=row, column=0, padx=10, pady=8, sticky="e")
            entry = ttk.Entry(popup)
            entry.grid(row=row, column=1, pady=8)
            self.custom_fluid[name] = entry

        make_field("Density [kg/m³]", 0)
        make_field("Dynamic Viscosity [Pa·s]", 1)
        make_field("Prandtl Number", 2)
        ttk.Button(popup, text="Save", command=popup.destroy).grid(row=3, column=1, pady=15)

    def calculate(self):
        try:
            data = {k: float(v.get()) for k, v in self.entries.items() if v.get()}
            T_base = data.get("Base Temperature [°C]")
            T_inf = data.get("Ambient Temperature [°C]")
            T_max = data.get("Maximum Allowable Temperature [°C]")
            velocity = data.get("Fluid Velocity [m/s]")
            pressure = data.get("Ambient Pressure [Pa]")

            mat = self.material_var.get()
            fluid = self.fluid_var.get()

            if self.fin_type == "straight":
                fin = StraightFin(mat, fluid, T_base, T_inf, T_max, velocity, pressure,
                                  data["Max Attachment Width [m]"], data["Max Attachment Height [m]"])
            elif self.fin_type == "pin":
                fin = PinFin(mat, fluid, T_base, T_inf, T_max, velocity, pressure,
                             data["Max Attachment Width [m]"], data["Max Attachment Height [m]"])
            elif self.fin_type == "annular":
                fin = AnnularFin(mat, fluid, T_base, T_inf, T_max, velocity, pressure,
                                 data["Inner Radius [m]"], data["Max Outer Radius [m]"], data["Max Height [m]"])
            else:
                raise ValueError("Unknown fin type")

            result = fin.optimize()
            if not result:
                messagebox.showwarning("No Solution", "No feasible fin design found within constraints.")
                return

            self.show_results(result)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred:\n{e}")

    def show_results(self, result):
        popup = Toplevel(self.root)
        popup.title("Optimization Results")
        popup.geometry("450x400")
        popup.config(bg="#f5f5f5")

        tk.Label(popup, text="Optimized Fin Design Results", font=("Segoe UI", 14, "bold"),
                 bg="#f5f5f5").pack(pady=10)

        text = tk.Text(popup, height=18, width=50, wrap="word", font=("Consolas", 10))
        text.pack(padx=10, pady=10)
        for k, v in result.items():
            text.insert(tk.END, f"{k:<15}: {v:.6f}\n" if isinstance(v, float) else f"{k:<15}: {v}\n")
        text.config(state="disabled")

        ttk.Button(popup, text="Close", command=popup.destroy).pack(pady=10)

    def clear_frame(self):
        for widget in self.root.winfo_children():
            widget.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = FinOptimizerGUI(root)
    root.mainloop()