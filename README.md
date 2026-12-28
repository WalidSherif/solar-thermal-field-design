# Solar Thermal Field Design

A design tool for flat-plate and evacuated-tube solar collector fields that supply process heat. For a given heat load, site and
collector, it determines the tilt, azimuth, row spacing and series-parallel arrangement with the lowest annual cost, and it
calculates the performance of the resulting field over the year.

**Open the program: <https://walidsherif.github.io/solar-thermal-field-design/>**

The program runs in the web browser. No installation is required.

![Dashboard with the three-dimensional field layout, the design inputs and the selected design](images/dashboard.png)

## Contents

1. [Scope](#1-scope)
2. [Base case](#2-base-case)
3. [Method](#3-method)
4. [Validation](#4-validation)
5. [Repository structure](#5-repository-structure)
6. [Installation and use](#6-installation-and-use)
7. [Data and prices](#7-data-and-prices)
8. [Limitations](#8-limitations)
9. [References](#9-references)

## 1. Scope

![System diagram: collector field, pump, cooler, heat exchanger and backup heater](docs/figures/new/system.png)

The collector field heats a closed water loop, which transfers the heat to the process water through a heat exchanger. A cooler
removes surplus heat, and a backup heater supplies the demand that the field does not meet.

| Page of the dashboard | Content |
|---|---|
| Field layout | Field in three dimensions, water temperatures, sun position and row shading through the day |
| Design summary | Inputs, selected design, constraints, investment, annual cost and pressure drop |
| Annual performance | Hourly profiles of two months and the monthly heat balance |
| Alternatives | Best field for each number of collectors in series |
| Drawings | System diagram, layout and result figures |
| Parametric study | Repeated optimization for a range of each input, and sensitivity analysis |
| Validation | Comparison with hand calculations, the collector certificate and published examples |
| Input data | All inputs with symbol, unit and note |

The option *Existing field* evaluates a field with a given arrangement instead of designing a new one. *Save results* exports the
summary, tables and figures.

## 2. Base case

The base case is a process that requires hot water in 10th of Ramadan City, Egypt. The field is sized for the mean conditions from
09:00 to 15:00 in October.

| Input | Symbol | Value | Unit |
|---|:-:|--:|---|
| Heat load | $`\dot Q`$ | 400 | kW |
| Feed inlet temperature | $`T_5`$ | 25 | °C |
| Outlet temperature | $`T_6`$ | 80 | °C |
| Heat exchanger temperature difference | $`\Delta T_{HX}`$ | 5 | K |
| Optical efficiency | $`\eta_0`$ | 0.726 | – |
| Heat loss coefficient | $`a_1`$ | 3.74 | W/m² K |
| Heat loss coefficient | $`a_2`$ | 0.006 | W/m² K² |
| Collector area (gross) | $`A_c`$ | 2.42 | m² |

| Result | Symbol | Value | Unit |
|---|:-:|--:|---|
| Collectors | $`N`$ | 420 | – |
| Collectors in series | $`N_s`$ | 7 | – |
| Parallel strings | $`N_p`$ | 60 | – |
| Tilt | $`\beta`$ | 24 | ° |
| Azimuth (south = 0) | $`\gamma`$ | 0 | ° |
| Row spacing | $`D`$ | 3.33 | m |
| Land area | $`A_{land}`$ | 2,049 | m² |
| Field efficiency | $`\eta_{field}`$ | 52.9 | % |
| Pressure drop | $`\Delta p`$ | 57 | kPa |
| Pumping power | $`\dot W_{pump}`$ | 246 | W |
| Solar heat used | $`Q_{year}`$ | 870 | MWh/year |
| Solar fraction | $`SF`$ | 74.5 | % |
| Investment | $`C`$ | 18.8 | million EGP |
| Annual cost | $`Z`$ | 2.80 | million EGP/year |
| Levelized cost of heat | $`LCOH`$ | 3.22 | EGP/kWh |

The monetary results depend on assumed prices (Section 7).

![Plan of the base case with ten rows, one series string and the section through two rows](docs/figures/new/layout.png)

## 3. Method

### 3.1 Solar geometry and row spacing

The position of the sun follows from the declination $`\delta`$, the hour angle $`\omega`$ and the latitude $`\phi`$ [1]:

```math
\begin{aligned}
\delta &= 23.45\,\sin\left[\frac{360\,(284+n)}{365}\right] \\
\sin\alpha_s &= \sin\delta\,\sin\phi+\cos\delta\,\cos\omega\,\cos\phi \\
\sin\gamma_s &= \frac{\cos\delta\,\sin\omega}{\cos\alpha_s}
\end{aligned}
```

The row spacing is the smallest distance without shading between two rows during the chosen hours of the shading criterion:

```math
D = \frac{W\sin\beta\,\cos(\gamma_s-\gamma)}{\tan\alpha_s}+W\cos\beta
```

The irradiance on the collectors is the sum of beam, diffuse and ground-reflected radiation, with the isotropic sky model [1]:

```math
I_C = I_B\cos\theta+I_{DH}\,\frac{1+\cos\beta}{2}+\rho\,(I_{BH}+I_{DH})\,\frac{1-\cos\beta}{2}
```

### 3.2 Collectors in series

The water temperature is calculated from collector to collector. The outlet of one collector is the inlet of the next:

```math
\begin{aligned}
\dot Q_{u,k} &= A_c\left[\eta_0\,K\,G-a_1\,(T_{m,k}-T_a)-a_2\,(T_{m,k}-T_a)^2\right] \\
T_{o,k} &= T_{i,k}+\frac{\dot Q_{u,k}}{\dot m\,c_p}, \qquad T_{i,k+1}=T_{o,k}, \qquad T_{m,k}=\frac{T_{i,k}+T_{o,k}}{2}
\end{aligned}
```

The flow of a string is the value that gives the required outlet temperature. The heat losses of the supply and return pipes are
included.

### 3.3 Piping and pump

The pump overcomes the pressure drop of the longest path. The friction factor in turbulent flow follows from the equation of Swamee
and Jain [2]:

```math
\begin{aligned}
\Delta p &= \left(f\,\frac{L}{d_i}+\sum K_f\right)\frac{\rho_w\,v^2}{2} \\
f &= \frac{0.25}{\left[\log_{10}\left(\dfrac{\varepsilon}{3.7\,d_i}+\dfrac{5.74}{Re^{0.9}}\right)\right]^2} \\
\dot W_{pump} &= \frac{\Delta p\,\dot V}{\eta_{pump}\,\eta_{motor}}
\end{aligned}
```

### 3.4 Optimization

The design is the solution of a deterministic mixed-integer nonlinear problem. The decision variables are the tilt, the azimuth, the
number of collectors in series and the number of strings in one row, $`\mathbf{x}=(\beta,\gamma,N_s,n_r)`$:

```math
\begin{aligned}
\min_{\mathbf{x}\in\mathcal{X}}\quad Z(\mathbf{x}) &= (CRF+f_m)\,C(\mathbf{x})+c_e\,t_{op}\,\dot W_{pump}(\mathbf{x}) \\
\text{subject to}\quad \dot Q_{field}(\mathbf{x}) &\ge \dot Q \\
\dot V_{min}\le\dot V_{string}(\mathbf{x}) &\le \dot V_{max} \\
T_{o,N_s}(\mathbf{x}) &\le T_{max} \\
\Delta p(\mathbf{x}) &\le p_{max} \\
v(\mathbf{x}) &\le v_{max} \\
L_x(\mathbf{x})\le L_{x,max}, \quad L_y(\mathbf{x}) &\le L_{y,max}
\end{aligned}
```

The constraints represent, in this order, the heat load, the limits of the collector for flow, temperature and pressure, the velocity in
the main pipe, and the size of the available land.

The search space is finite, and every combination is evaluated. In the base case, 112,710 fields are calculated and 19,814 of them are
feasible. The result is therefore the global optimum of the discretized problem and does not depend on a starting point.

### 3.5 Annual performance and cost

The selected field is simulated for every hour of the mean day of each month. The solar fraction and the levelized cost of heat are

```math
SF = \frac{Q_{year}}{Q_{demand}}, \qquad
LCOH = \frac{C\,(CRF+f_m)+c_e\,E_{pump}}{Q_{year}}, \qquad
CRF = \frac{i}{1-(1+i)^{-n_y}}
```

### 3.6 Nomenclature

| Symbol | Quantity | Symbol | Quantity |
|:-:|---|:-:|---|
| $`A_c`$ | collector area | $`T_a`$ | ambient temperature |
| $`C`$ | investment | $`T_{i,k},\ T_{o,k}`$ | inlet and outlet temperature of collector k |
| $`c_e`$ | electricity price | $`T_{m,k}`$ | mean fluid temperature of collector k |
| $`c_p`$ | specific heat | $`t_{op}`$ | annual operating time |
| $`d_i`$ | inner pipe diameter | $`v`$ | flow velocity |
| $`E_{pump}`$ | annual pump energy | $`\dot V`$ | volume flow |
| $`f`$ | friction factor | $`W`$ | slope length of the collector |
| $`f_m`$ | annual maintenance fraction | $`\alpha_s,\ \gamma_s`$ | solar altitude and solar azimuth |
| $`G`$ | mean irradiance on the collector plane | $`\beta,\ \gamma`$ | tilt and azimuth of the collector |
| $`I_B,\ I_{BH},\ I_{DH}`$ | beam normal, beam horizontal and diffuse horizontal irradiance | $`\varepsilon`$ | pipe roughness |
| $`i,\ n_y`$ | discount rate and lifetime | $`\eta_{pump},\ \eta_{motor}`$ | efficiency of pump and motor |
| $`K`$ | factor for incidence angle and dust | $`\theta`$ | angle of incidence |
| $`K_f`$ | loss coefficient of a fitting | $`\rho`$ | ground reflectance |
| $`L`$ | pipe length | $`\rho_w`$ | density of water |
| $`L_x,\ L_y`$ | sides of the plot | $`CRF`$ | capital recovery factor |
| $`\dot m`$ | flow of one string | $`Re`$ | Reynolds number |
| $`n`$ | day of the year | $`\mathcal{X}`$ | search space |
| $`n_r`$ | strings in one row | $`Q_{year},\ Q_{demand}`$ | solar heat used and heat demand of one year |

## 4. Validation

The program is compared with 37 reference values, which are calculated independently of the functions under test. All checks pass.

| Group | Checks | Largest deviation (%) |
|---|--:|--:|
| Collector certificate | 6 | 0.30 |
| Evacuated-tube collector | 4 | 0.35 |
| Solar geometry | 4 | < 0.01 |
| Row spacing | 3 | 0.01 |
| Irradiance on a tilted plane | 1 | < 0.01 |
| Series string | 7 | < 0.01 |
| Hydraulics | 5 | 2.54 |
| Complete design | 4 | 0.06 |
| Optimization | 2 | < 0.01 |
| Weather data | 1 | 0.32 |

The largest deviation occurs in the pressure drop of the headers, for which the program uses a simplified formula.

## 5. Repository structure

```
solar-thermal-field-design
├── inputs.ini             inputs, prices and assumptions, with units and notes
├── main.py                command line of the program
├── requirements.txt       Python packages
├── solar_field            calculation
│   ├── config.py          reading and checking of the inputs
│   ├── calculation
│   │   ├── solar.py       sun position, irradiance, shading, row spacing
│   │   ├── thermal.py     collector efficiency, series string, water properties
│   │   ├── hydraulics.py  pipe sizes, pressure drop, pump, pipe heat loss
│   │   ├── design.py      optimization, constraints, cost
│   │   └── simulate.py    daily and annual performance
│   ├── studies            parametric study and validation
│   └── reporting          summary, tables and figures
├── dashboard
│   ├── server.py          local server of the dashboard
│   ├── web                page, three-dimensional view and charts
│   └── online             version that runs in the web browser
├── data                   weather of seven cities, table of steel pipes
├── docs                   published web page, generated by dashboard/online/build.py
└── images                 picture of this document
```

## 6. Installation and use

The local version requires Python 3.10 or newer.

```
git clone https://github.com/WalidSherif/solar-thermal-field-design.git
cd solar-thermal-field-design
python -m pip install -r requirements.txt
python main.py
```

| Command | Function |
|---|---|
| `python main.py` | Opens the dashboard in a separate window |
| `python main.py design` | Designs the field for `inputs.ini` |
| `python main.py evaluate` | Evaluates the existing field of the group `fixed_field` |
| `python main.py parametric` | Runs the parametric study |
| `python main.py validate` | Runs the validation checks |
| `python main.py all` | Runs design, parametric study and validation |

The results are written to the folder `outputs`. Inputs are changed in `inputs.ini` or for a single run:

```
python main.py design --set site.city=Aswan site.month=1 process.heat_load_kW=500
```

The web page in `docs` contains a copy of the program and the results of the base case. After a change of the inputs or of the program,
it is generated again with

```
python dashboard/online/build.py
```

The web page runs the same Python program in the browser with [Pyodide](https://pyodide.org). The inputs of a visitor stay in the
browser. The first opening requires an internet connection to load Python.

## 7. Data and prices

| Data | Source |
|---|---|
| Irradiance, temperature and wind | NASA POWER, hourly data of 2015 to 2024, averaged to a mean day of each month [3] |
| Collector | Solimpeks Wunder ALS 2512, Solar Keymark certificate 011-7S1941 F [4] and manual [5] |
| Pump | Grundfos MAGNA3 50-120 F, data sheet and list price [6] |
| Limits of flow velocity and insulation, cooler capacity | Kingspan Solar design guidelines [7] |
| Land price | Government price of industrial land in 10th of Ramadan City, 2026 [8] |
| Electricity price | Tariff for low-voltage industry in Egypt, 2026 [9] |
| Balancing and ball valves | Egyptian price list, December 2026 [10] |

All other prices, including the collector price, are assumptions. They must be replaced by supplier quotations before the monetary
results are used for a decision.

## 8. Limitations

- The weather is represented by mean days. The output of individual days varies.
- The isotropic sky model gives slightly less irradiance on tilted planes than anisotropic models.
- The heat required to warm the collectors each morning is not included, and no storage tank is considered.
- The temperature difference of the heat exchanger is constant.
- Rows are treated as very long, which slightly overestimates the shading. Surrounding buildings are not considered.
- The results are a preliminary design. The arrangement, the flow limits and the protection against overheating must be confirmed by
  the supplier.

## 9. References

1. J. A. Duffie and W. A. Beckman, *Solar Engineering of Thermal Processes*, 4th ed., Wiley, 2013.
2. P. K. Swamee and A. K. Jain, "Explicit equations for pipe-flow problems", *Journal of the Hydraulics Division* (ASCE) 102(5),
   657–664, 1976. <https://doi.org/10.1061/JYCEAJ.0004542>
3. NASA Langley Research Center, POWER Project, hourly data 2015–2024. <https://power.larc.nasa.gov>
4. DIN CERTCO, Solar Keymark certificate 011-7S1941 F, Solimpeks Wunder ALS, 2022.
   <https://www.dincertco.de/logos/011-7S1941%20F.pdf>
5. Solimpeks, Wunder ALS 2512 user manual. <https://solimpeks.com/uploads/docs/wunder-als-2512.pdf>
6. Grundfos, data sheet of the MAGNA3 50-120 F, product 97924284, 2020.
   <https://hange.ee/laadi-alla/8ab39c2c-be13-47a7-b4ca-fc49d3082f96>
7. Kingspan Solar, commercial design guidelines.
   <https://www.slideshare.net/KingspanSolar/kingspan-solar-commercial-design-guidelines>
8. EnterpriseAM Egypt, "Gov't raises industrial land prices again as it widens payment and tenure options", 20 August 2026.
   <https://enterpriseam.com/egypt/2026/08/20/govt-raises-industrial-land-prices-again-as-it-widens-payment-and-tenure-options/>
9. Harmoniq Technologies, industrial electricity costs in Egypt, 2026. <https://harmoniqtechnologies.com/regions/egypt.html>
10. Eng Price List, indicative construction prices in Egypt, December 2026.
    <https://engpricelist.com/ar/eg/category/164-balance-valve>
