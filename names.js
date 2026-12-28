// Names, symbols and units of the inputs, as in the nomenclature of the report. "T_5" is written as T with the index 5.

export const SECTIONS = {
  site: "Site and climate", process: "Heat demand", collector: "Collector", fluid: "Heat transfer fluid",
  orientation: "Orientation and row spacing", land: "Land and layout", piping: "Piping", pump: "Pump", protection: "Overheating protection",
  cost: "Economic data", optimizer: "Optimization", fixed_field: "Existing field", parametric: "Parametric study", combined: "Combined study and sensitivity",
};

export const NAMES = {
  "site.city": ["City", "", ""], "site.month": ["Design month", "", ""], "site.irradiance_model": ["Irradiance data", "", ""],
  "site.ambient_temperature_C": ["Ambient temperature", "T_a", "°C"], "site.irradiance_factor": ["Irradiance factor", "", "–"],
  "site.albedo": ["Ground reflectance", "ρ", "–"], "site.soiling_factor": ["Dust factor", "f_d", "–"], "site.soiling_per_day": ["Dust loss per day without cleaning", "", "1/day"],

  "process.heat_load_kW": ["Heat load", "Q̇", "kW"], "process.feed_inlet_C": ["Feed inlet temperature", "T_5", "°C"], "process.outlet_C": ["Outlet temperature", "T_6", "°C"],
  "process.exchanger_approach_K": ["Heat exchanger", "ΔT_HX", "K"], "process.operating_start_h": ["Start of operation", "", "h"], "process.operating_end_h": ["End of operation", "", "h"],
  "process.sizing_start_h": ["Start of the sizing period", "", "h"], "process.sizing_end_h": ["End of the sizing period", "", "h"],

  "collector.name": ["Model", "", ""], "collector.eta0": ["Optical efficiency", "η_0", "–"], "collector.a1": ["Heat loss coefficient", "a_1", "W/m²K"], "collector.a2": ["Heat loss coefficient", "a_2", "W/m²K²"],
  "collector.area_m2": ["Collector area", "A_c", "m²"], "collector.gross_m2": ["Gross area", "", "m²"], "collector.width_m": ["Width", "", "m"], "collector.length_m": ["Length", "W", "m"],
  "collector.heat_capacity": ["Heat capacity", "a_5", "kJ/m²K"], "collector.iam": ["Incidence angle modifier, 0° to 90°", "K_b", "–"], "collector.diffuse_iam": ["Modifier for diffuse light", "K_d", "–"],
  "collector.flow_min_Lh": ["Minimum flow", "V̇_min", "L/h"], "collector.flow_max_Lh": ["Maximum flow", "V̇_max", "L/h"], "collector.pressure_drop_model": ["Pressure drop model", "", ""],
  "collector.riser_count": ["Number of risers", "", "–"], "collector.riser_inner_mm": ["Riser inner diameter", "", "mm"], "collector.manifold_inner_mm": ["Manifold inner diameter", "", "mm"],
  "collector.dp_k1": ["Pressure drop coefficient", "k_1", "Pa/(L/h)"], "collector.dp_k2": ["Pressure drop coefficient", "k_2", "Pa/(L/h)²"], "collector.max_pressure_bar": ["Maximum pressure", "p_max", "bar"],
  "collector.max_temperature_C": ["Maximum operating temperature", "T_max", "°C"], "collector.stagnation_temperature_C": ["Stagnation temperature", "", "°C"],

  "fluid.type": ["Fluid", "", ""], "fluid.density": ["Density", "ρ_w", "kg/m³"], "fluid.cp": ["Specific heat", "c_p", "J/kgK"], "fluid.viscosity": ["Dynamic viscosity", "μ", "Pa s"],

  "orientation.tilt": ["Tilt", "β", "°"], "orientation.azimuth": ["Azimuth (west +)", "γ", "°"], "orientation.tilt_min": ["Minimum tilt", "β_min", "°"], "orientation.tilt_max": ["Maximum tilt", "β_max", "°"],
  "orientation.azimuth_limit": ["Largest azimuth", "γ_max", "°"], "orientation.row_pitch_m": ["Row spacing", "D", "m"], "orientation.shading_month": ["Month of the shading criterion", "", ""],
  "orientation.shading_day": ["Day of the shading criterion", "", ""], "orientation.shading_start_h": ["Start of the shade-free period", "", "h"], "orientation.shading_end_h": ["End of the shade-free period", "", "h"],
  "orientation.min_aisle_m": ["Smallest gap between rows", "", "m"],

  "land.available_width_m": ["Available land, side 1", "L_x,max", "m"], "land.available_depth_m": ["Available land, side 2", "L_y,max", "m"], "land.edge_margin_m": ["Edge margin", "b_e", "m"],
  "land.header_space_m": ["Header strip", "b_h", "m"], "land.gap_between_collectors_m": ["Gap between collectors", "", "m"], "land.gap_between_strings_m": ["Gap between strings", "", "m"],

  "piping.plant_distance_m": ["Distance to the plant room", "", "m"], "piping.max_velocity_ms": ["Maximum velocity", "v_max", "m/s"], "piping.min_DN": ["Smallest pipe, DN", "", "mm"],
  "piping.roughness_mm": ["Wall roughness", "ε", "mm"], "piping.insulation_per_diameter": ["Insulation thickness / inner diameter", "", "–"], "piping.insulation_mm": ["Smallest insulation thickness", "", "mm"],
  "piping.insulation_k": ["Conductivity of the insulation", "", "W/mK"], "piping.outside_h": ["Outside heat transfer coefficient", "", "W/m²K"],
  "piping.K_elbow": ["Loss coefficient, elbow", "K_f", "–"], "piping.K_tee_branch": ["Loss coefficient, tee branch", "K_f", "–"], "piping.K_ball_valve": ["Loss coefficient, ball valve", "K_f", "–"],
  "piping.K_check_valve": ["Loss coefficient, check valve", "K_f", "–"], "piping.K_strainer": ["Loss coefficient, strainer", "K_f", "–"], "piping.main_elbows": ["Elbows in the main pipe", "", "–"], "piping.string_elbows": ["Elbows in a string", "", "–"],
  "piping.heat_exchanger_kPa": ["Pressure drop, heat exchanger", "", "kPa"], "piping.balancing_valve_kPa": ["Pressure drop, balancing valve", "", "kPa"],

  "pump.name": ["Model", "", ""], "pump.curve_flow_m3h": ["Pump curve, flow", "", "m³/h"], "pump.curve_head_m": ["Pump curve, head", "", "m"], "pump.pump_efficiency": ["Efficiency of the pump", "η_pump", "–"],
  "pump.motor_efficiency": ["Efficiency of the motor", "η_motor", "–"], "pump.max_speed_ratio": ["Highest flow / design flow", "", "–"], "protection.cooler_W_per_m2": ["Cooler capacity per collector area", "", "W/m²"],

  "cost.collector_price": ["Price of one collector", "", "EGP"], "cost.support_per_m2": ["Support structure", "", "EGP/m²"], "cost.fittings_fraction": ["Fittings / pipe cost", "", "–"],
  "cost.string_valves": ["Valves of one string", "c_v", "EGP"], "cost.heat_exchanger": ["Heat exchanger", "", "EGP"], "cost.pump_price": ["One pump", "", "EGP"], "cost.cooler_per_kW": ["Cooler", "", "EGP/kW"],
  "cost.expansion_vessel": ["Expansion and safety", "", "EGP"], "cost.controls": ["Controls", "", "EGP"], "cost.installation_fraction": ["Installation / equipment cost", "", "–"],
  "cost.contingency_fraction": ["Contingency / equipment cost", "", "–"], "cost.land_per_m2": ["Land price", "c_land", "EGP/m²"], "cost.electricity_per_kWh": ["Electricity price", "c_e", "EGP/kWh"],
  "cost.maintenance_fraction": ["Annual maintenance fraction", "f_m", "–"], "cost.discount_rate": ["Discount rate", "i", "–"], "cost.lifetime_years": ["Lifetime", "n_y", "years"], "cost.egp_per_eur": ["Exchange rate", "", "EGP/EUR"],

  "optimizer.max_series": ["Longest string", "N_s,max", "–"],

  "fixed_field.series": ["Collectors in series", "N_s", "–"], "fixed_field.parallel_strings": ["Strings in parallel", "N_p", "–"], "fixed_field.strings_per_row": ["Strings in one row", "n_r", "–"],
  "fixed_field.tilt": ["Tilt", "β", "°"], "fixed_field.azimuth": ["Azimuth (west +)", "γ", "°"], "fixed_field.row_pitch_m": ["Row spacing", "D", "m"], "fixed_field.flow_kgs": ["Total flow", "ṁ_total", "kg/s"],
  "fixed_field.control": ["Pump control", "", ""], "fixed_field.summer_month": ["Summer month", "", ""], "fixed_field.winter_month": ["Winter month", "", ""],

  "combined.x": ["Input on the horizontal axis", "", ""], "combined.x_values": ["Values", "", ""], "combined.y": ["Input on the vertical axis", "", ""], "combined.y_values": ["Values", "", ""],
  "combined.tornado_change": ["Change of each input", "", "–"], "combined.tornado_inputs": ["Inputs of the sensitivity study", "", ""],
};

const words = { nasa: "NASA POWER", clearsky: "Clear sky", water: "Water", custom: "Constant properties", variable: "Variable speed", constant: "Constant speed", geometry: "From the tubes", coefficients: "From the chart (k₁, k₂)" };
export const word = v => words[v] || v;

// name, symbol and unit of an input; the values of a study carry the name of the input that is varied
export function describe(name) {
  if (NAMES[name]) return NAMES[name];
  const [section, ...rest] = name.split("."), key = rest.join(".");
  if (section === "parametric" && NAMES[key]) return NAMES[key];
  return [key.replace(/_/g, " "), "", ""];
}

// "Q̇_field" -> italic letter with an index, for a cell of a table
export function symbol(text) {
  const box = document.createElement("span"); box.className = "sym";
  for (const part of text.split(/([\p{L}\p{M}]+(?:_[\p{L}\d,]+(?:_\p{L})?)?)/u)) {
    if (!part) continue;
    const m = part.match(/^([\p{L}\p{M}]+)(?:_(.+))?$/u);
    if (!m) { box.append(part); continue; }
    const i = document.createElement("i"); i.textContent = m[1]; box.append(i);
    if (m[2]) { const s = document.createElement("sub"); const [low, lower] = m[2].split("_"); s.textContent = low; if (lower) { const t = document.createElement("sub"); t.textContent = lower; s.append(t); } box.append(s); }
  }
  return box;
}
