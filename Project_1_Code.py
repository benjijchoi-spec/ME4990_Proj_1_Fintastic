import math

# ============================
# Base Class
# ============================
class FinDesign:
    def __init__(self, material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure):
        # Convert Celsius → Kelvin internally
        self.T_base = T_base_C + 273.15
        self.T_inf = T_inf_C + 273.15
        self.T_max = T_max_C + 273.15
        self.material = material
        self.fluid = fluid
        self.velocity = velocity
        self.pressure = pressure  # absolute pressure in Pa expected

        # material properties
        self.k_material, self.rho_material = self.get_material_props(material)

        # fluid properties - now include fluid density (rho_fluid)
        T_film = 0.5 * (self.T_base + self.T_inf)
        self.mu, self.k_f, self.cp, self.rho_fluid = self.get_fluid_props(fluid, pressure, T_film)

    def get_material_props(self, material):
        materials = {
            "aluminum": (205, 2700),
            "copper": (385, 8960),
            "steel": (50, 7850),
            "brass": (120, 8500)
        }
        return materials.get(material.lower(), (200, 2700))  # default

    def get_fluid_props(self, fluid, pressure_pa, T_film_K):
        """
        Returns (dynamic viscosity [Pa.s], thermal conductivity [W/m.K],
                 specific heat [J/kg.K], density [kg/m^3])
        pressure_pa: absolute pressure in Pa
        T_film_K: film temperature in K
        """
        if fluid.lower() == "air":
            R_air = 287.05  # J/(kg·K)
            rho = pressure_pa / (R_air * T_film_K)
            mu = 1.81e-5  # Pa·s (approx at 300 K)
            k = 0.026
            cp = 1005
        elif fluid.lower() == "water":
            rho = 1000.0
            mu = 8.9e-4
            k = 0.6
            cp = 4181
        elif fluid.lower() == "coolant":
            rho = 1050.0
            mu = 5.0e-4
            k = 0.4
            cp = 3500
        else:
            # fallback to air-like
            R_air = 287.05
            rho = pressure_pa / (R_air * T_film_K)
            mu = 1.81e-5
            k = 0.026
            cp = 1005

        return mu, k, cp, rho

    def within_temp_limit(self, T_tip):
        return T_tip <= self.T_max

    def compute_h(self, L_c):
        """
        Calculates convective heat transfer coefficient (h) from characteristic length L_c.
        Uses Churchill–Bernstein correlation. L_c should be a physically meaningful length
        (e.g., fin length or pin diameter depending on context).
        """
        # Fluid properties
        Pr = self.cp * self.mu / self.k_f

        # Prevent unphysically small length scale for correlation
        L_eff = max(L_c, 0.005)  # enforce minimum 5 mm (adjust if desired)

        # Reynolds based on fluid density
        Re = self.rho_fluid * self.velocity * L_eff / self.mu
        Re = min(Re, 2e5)  # clamp Re to a reasonable upper bound for correlation stability

        # Churchill–Bernstein correlation for external flow
        Nu = 0.3 + (0.62 * Re ** 0.5 * Pr ** (1 / 3)) / ((1 + (0.4 / Pr) ** (2 / 3)) ** 0.25) * (
                (1 + (Re / 282000) ** (5 / 8)) ** 0.8)

        h = Nu * self.k_f / L_eff

        # realistic bounds (adjustable)
        h = max(min(h, 15000), 5)

        # return h and some diagnostics optionally if you want
        return h, Re, Nu, L_eff

# ============================
# Straight Fin Class
# ============================
class StraightFin(FinDesign):
    def __init__(self, material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure,
                 max_width, max_height):
        super().__init__(material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure)
        self.max_width = max_width
        self.max_height = max_height

    def optimize(self):
        best = {"mass": float("inf")}
        base_area = self.max_width * self.max_height

        for n_fins in range(2, 30):
            pitch = self.max_width / n_fins
            max_t = pitch * 0.8

            for t in [i * 0.0005 for i in range(1, int(max_t / 0.0005))]:
                for L in [i * 0.002 for i in range(2, int(self.max_height / 0.002))]:
                    A_c = t * pitch
                    P = 2 * (t + pitch)
                    Re = self.rho_fluid * self.velocity * t / self.mu
                    # Choose characteristic length for convective correlation. Use fin length L.
                    h_local, Re_calc, Nu_calc, L_eff_used = self.compute_h(L)

                    m = math.sqrt(h_local * P / (self.k_material * A_c))
                    x = m * L
                    if x > 700:
                        T_tip = self.T_inf
                    else:
                        T_tip = self.T_inf + (self.T_base - self.T_inf) / math.cosh(x)

                    if self.within_temp_limit(T_tip):
                        eta = math.tanh(m * L) / (m * L)
                        Q_per_fin = h_local * P * L * eta * (self.T_base - self.T_inf)
                        mass_per_fin = self.rho_material * A_c * L
                        total_Q = Q_per_fin * n_fins
                        total_mass = mass_per_fin * n_fins

                        if total_mass < best["mass"]:
                            best = {
                                "type": "Straight Fin",
                                "n_fins": n_fins,
                                "t": t,
                                "L": L,
                                "pitch": pitch,
                                "mass": total_mass,
                                "T_tip": T_tip - 273.15,
                                "eta": eta,
                                "Q_total": total_Q,
                                "h": h_local
                            }
        return best if best["mass"] != float("inf") else None

# ============================
# Pin Fin Class
# ============================
class PinFin(FinDesign):
    def __init__(self, material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure,
                 max_width, max_height):
        super().__init__(material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure)
        self.max_width = max_width
        self.max_height = max_height

    def optimize(self):
        best = {"mass": float("inf")}
        base_area = self.max_width * self.max_height

        for n_pins_x in range(2, 15):
            for n_pins_y in range(2, 15):
                n_pins = n_pins_x * n_pins_y
                pitch_x = self.max_width / n_pins_x
                pitch_y = self.max_height / n_pins_y
                max_d = min(pitch_x, pitch_y) * 0.7

                for d in [i * 0.001 for i in range(1, int(max_d / 0.001))]:
                    for L in [i * 0.002 for i in range(2, 40)]:
                        A_c = math.pi * (d / 2) ** 2
                        P = math.pi * d
                        Re = self.rho_fluid * self.velocity * d / self.mu
                        h_local, Re_calc, Nu_calc, L_eff_used = self.compute_h(max(d, 0.005))
                        m = math.sqrt(h_local * P / (self.k_material * A_c))
                        x = m * L
                        if x > 700:
                            T_tip = self.T_inf
                        else:
                            T_tip = self.T_inf + (self.T_base - self.T_inf) / math.cosh(x)

                        if self.within_temp_limit(T_tip):
                            eta = math.tanh(m * L) / (m * L)
                            Q_per_pin = h_local * P * L * eta * (self.T_base - self.T_inf)
                            mass_per_pin = self.rho_material * A_c * L
                            total_Q = Q_per_pin * n_pins
                            total_mass = mass_per_pin * n_pins

                            if total_mass < best["mass"]:
                                best = {
                                    "type": "Pin Fin",
                                    "n_pins": n_pins,
                                    "d": d,
                                    "L": L,
                                    "mass": total_mass,
                                    "T_tip": T_tip - 273.15,
                                    "eta": eta,
                                    "Q_total": total_Q,
                                    "h": h_local
                                }
        return best if best["mass"] != float("inf") else None

# ============================
# Annular Fin Class
# ============================
class AnnularFin(FinDesign):
    def __init__(self, material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure,
                 inner_radius, max_outer_radius, max_height):
        super().__init__(material, fluid, T_base_C, T_inf_C, T_max_C, velocity, pressure)
        self.inner_radius = inner_radius
        self.max_outer_radius = max_outer_radius
        self.max_height = max_height

    def optimize(self):
        best = {"mass": float("inf")}
        for n_fins in range(1, 15):
            spacing = self.max_height / n_fins
            max_t = spacing * 0.8

            for t in [i * 0.0005 for i in range(1, int(max_t / 0.0005))]:
                for r_o in [self.inner_radius + i * 0.001
                            for i in range(1, int((self.max_outer_radius - self.inner_radius) / 0.001))]:
                    r_i = self.inner_radius
                    L = r_o - r_i
                    A_c = t * 2 * math.pi * r_i
                    P = 2 * math.pi * (r_i + r_o)
                    Re = self.rho_fluid * self.velocity * L / self.mu
                    h_local, Re_calc, Nu_calc, L_eff_used = self.compute_h(L)
                    m = math.sqrt(h_local * P / (self.k_material * A_c))
                    x = m * L
                    if x > 700:
                        T_tip = self.T_inf
                    else:
                        T_tip = self.T_inf + (self.T_base - self.T_inf) / math.cosh(x)

                    if self.within_temp_limit(T_tip):
                        eta = math.tanh(m * L) / (m * L)
                        Q_per_fin = h_local * P * L * eta * (self.T_base - self.T_inf)
                        mass_per_fin = self.rho_material * (math.pi * (r_o ** 2 - r_i ** 2)) * t
                        total_Q = Q_per_fin * n_fins
                        total_mass = mass_per_fin * n_fins

                        if total_mass < best["mass"]:
                            best = {
                                "type": "Annular Fin",
                                "n_fins": n_fins,
                                "t": t,
                                "r_o": r_o,
                                "r_i": r_i,
                                "L": L,
                                "mass": total_mass,
                                "T_tip": T_tip - 273.15,
                                "eta": eta,
                                "Q_total": total_Q,
                                "h": h_local
                            }
        return best if best["mass"] != float("inf") else None

# ============================
# Main Program
# ============================
def main():
    print("=== Thermal Fin Design Optimizer ===")
    fin_type = input("Enter fin type (straight / pin / annular): ").strip().lower()

    material = input("Material (aluminum/copper/steel/brass): ")
    fluid = input("Fluid type (air/water/coolant): ")
    T_base = float(input("Base temperature [°C]: "))
    T_inf = float(input("Ambient temperature [°C]: "))
    T_max = float(input("Maximum allowable temperature [°C]: "))
    velocity = float(input("Fluid velocity [m/s]: "))
    pressure = float(input("Ambient pressure [Pa]: "))

    if fin_type == "straight":
        max_width = float(input("Max attachment width [m]: "))
        max_height = float(input("Max attachment height [m]: "))
        fin = StraightFin(material, fluid, T_base, T_inf, T_max, velocity, pressure, max_width, max_height)

    elif fin_type == "pin":
        max_width = float(input("Max attachment width [m]: "))
        max_height = float(input("Max attachment height [m]: "))
        fin = PinFin(material, fluid, T_base, T_inf, T_max, velocity, pressure, max_width, max_height)

    elif fin_type == "annular":
        inner_radius = float(input("Inner radius [m]: "))
        max_outer_radius = float(input("Max outer radius [m]: "))
        max_height = float(input("Max height [m]: "))
        fin = AnnularFin(material, fluid, T_base, T_inf, T_max, velocity, pressure,
                         inner_radius, max_outer_radius, max_height)
    else:
        print("Invalid fin type.")
        return

    result = fin.optimize()
    if result:
        print("\n=== Optimized Fin Design ===")
        for k, v in result.items():
            if isinstance(v, float):
                print(f"{k}: {v:.6f}")
            else:
                print(f"{k}: {v}")
    else:
        print("No feasible fin design found within constraints.")


if __name__ == "__main__":
    main()