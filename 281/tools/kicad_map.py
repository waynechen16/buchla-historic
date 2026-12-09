"""Symbol, footprint and pin map shared by gen_kicad.py and check_kicad.py.
The netlist keeps logical pin names (A/K, B/C/E, D/G/S, E1/B1/C1 ...); KiCad symbols use pin numbers.
pins: netlist pin name -> KiCad pin number (identity when missing). nc: KiCad pins the netlist does not list."""
import re
FP={"R":"Resistor_SMD:R_0603_1608Metric","R0805":"Resistor_SMD:R_0805_2012Metric","R1206":"Resistor_SMD:R_1206_3216Metric",
    "C":"Capacitor_SMD:C_0603_1608Metric","C0805":"Capacitor_SMD:C_0805_2012Metric","C1206":"Capacitor_SMD:C_1206_3216Metric",
    "C1210":"Capacitor_SMD:C_1210_3225Metric","CP":"Capacitor_SMD:CP_Elec_5x5.4",
    "CPPS":"281:C_PPS_Panasonic_ECHU_6041",
    "SOD323":"Diode_SMD:D_SOD-323","SOD123":"Diode_SMD:D_SOD-123","LED":"LED_SMD:LED_0805_2012Metric",
    "SO14":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm","SO8":"Package_SO:SOIC-8_3.9x4.9mm_P1.27mm","SO16":"Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
    "SOT23":"Package_TO_SOT_SMD:SOT-23","SOT363":"Package_TO_SOT_SMD:SOT-363_SC-70-6",
    "TRIM":"Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical","RV":"281:Potentiometer_Alpha_RV09AF-40_Single_Vertical",
    "J":"Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles","J21":"Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical",
    "SW":"281:SW_Toggle_Dailywell_2MS1_SPDT",
    "SW3":"281:SW_Salecom_T812_PCB"}              # ON-ON-ON mode switch Salecom T812, soldered to the control board front (SPEC 8.2, 2026-12-09)
DIODE={"K":"1","A":"2"}
DS={"TL074H":"https://www.ti.com/lit/gpn/TL074H","TL072H":"https://www.ti.com/lit/gpn/TL072H","LM13700":"https://www.ti.com/lit/ds/symlink/lm13700.pdf",
    "CD4001B":"https://www.ti.com/lit/ds/symlink/cd4001b.pdf","CD4066B":"https://www.ti.com/lit/ds/symlink/cd4066b.pdf",
    "LM4040-5.0":"https://www.ti.com/lit/ds/symlink/lm4040.pdf"}
def sym(ref,row):
    """-> (lib_id, footprint, pins, nc)"""
    v=row["value"]; sp=row["spec"]; c=re.match(r"[A-Z]+",ref)[0]
    if c=="R": return "Device:R",FP["R1206" if "1206" in sp else "R0805" if "0805" in sp else "R"],{},()
    if c=="C":
        if v=="10u": return "Device:C_Polarized",FP["CP"],{},()
        return "Device:C",FP["CPPS" if "6041" in sp else "C1210" if "1210" in sp else "C1206" if "1206" in sp else "C0805" if "0805" in sp else "C"],{},()
    if c=="RV": return ("Device:R_Potentiometer_Trim",FP["TRIM"],{},()) if "trim" in v else ("Device:R_Potentiometer_MountingPin",FP["RV"],{},())
    if c=="D":
        if v=="LED": return "Device:LED",FP["LED"],DIODE,()
        if v.startswith("BZT52"): return "Device:D_Zener",FP["SOD123"],DIODE,()
        if v=="B5819W": return "Device:D_Schottky",FP["SOD123"],DIODE,()
        return "Device:D",FP["SOD323"],DIODE,()
    if c=="Q":
        if v=="PMP5201Y":                         # Nexperia datasheet v.6 (2026-07-22), SOT363-3: 1 B1, 2 B2, 3 C2, 4 E2, 5 E1, 6 C1
            return "281:Q_Dual_PNP_PNP_B1B2C2E2E1C1",FP["SOT363"],{"B1":"1","B2":"2","C2":"3","E2":"4","E1":"5","C1":"6"},()
        if v=="MMBT3904": return "Transistor_BJT:MMBT3904",FP["SOT23"],{"B":"1","E":"2","C":"3"},()
        if v=="MMBF4393": return "Device:Q_NJFET_DSG",FP["SOT23"],{"D":"1","S":"2","G":"3"},()
    if c=="IC":
        if v=="LM4040-5.0": return "Reference_Voltage:LM4040DBZ-5",FP["SOT23"],DIODE,("3",)
        return {"TL074H":("Amplifier_Operational:TL074",FP["SO14"]),"TL072H":("Amplifier_Operational:TL072",FP["SO8"]),
                "LM13700":("Amplifier_Operational:LM13700",FP["SO16"]),"CD4001B":("4xxx:4001",FP["SO14"]),
                "CD4066B":("4xxx:4066",FP["SO14"])}[v]+({},())
    if c=="MH": return "Mechanical:MountingHole_Pad",("281:Standoff_SMT_M3_D5.5_Pin4" if int(ref[2:])<10 else "MountingHole:MountingHole_3.2mm_M3_Pad"),{},()   # SMT standoff on the control board, M3 hole on the main board (SPEC 6)
    if c=="J" and re.match(r"\dx\d+ (pin header|socket)$",v):      # board to board H1-H4 (SPEC 6)
        n,k,kind=re.match(r"(\d)x(\d+) (\w+)",v).groups(); L="PinHeader" if kind=="pin" else "PinSocket"
        return f"Connector_Generic:Conn_0{n}x{int(k):02d}"+("_Odd_Even" if n=="2" else ""),f"Connector_{L}_2.54mm:{L}_{n}x{int(k):02d}_P2.54mm_Vertical",{},()
    if c=="J": return ("Connector_Generic:Conn_02x05_Odd_Even",FP["J21"],{},()) if ref=="J21" else ("Connector_Audio:AudioJack2_SwitchT",FP["J"],{},())
    if c=="SW":
        if v=="SPDT": return "Switch:SW_SPDT",FP["SW"],{},()
        return "Switch:SW_SP3T",FP["SW3"],{"C":"3","1":"1","2":"2","3":"4"},()   # pin 3 of the symbol is the common
    raise KeyError(ref)
