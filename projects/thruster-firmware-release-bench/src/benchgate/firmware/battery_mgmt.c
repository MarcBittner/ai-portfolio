double pack_derate(double cell_volts) {
    if (cell_volts >= 3.4) return 1.0;
    if (cell_volts <= 3.0) return 0.0;
    return (cell_volts - 3.0) / 0.4;
}
