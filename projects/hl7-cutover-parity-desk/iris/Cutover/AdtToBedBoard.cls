/// ADT admit, transfer and update messages to the bed board.
Class Cutover.AdtToBedBoard Extends Cutover.Base
{

ClassMethod Transform(source As EnsLib.HL7.Message, Output target As EnsLib.HL7.Message, ByRef aux) As %Status
{
    set sc = ..Start(source, .target)
    quit:$$$ISERR(sc) sc

    set pid = ..IndexOf(target, "PID")
    set ids = source.GetValueAt(pid_":3")
    set mrn = $piece(ids, "~", 1)
    // fix: mrn
    if ..Has(.aux, "mrn") {
        for r=1:1:$length(ids, "~") {
            set id = $piece(ids, "~", r)
            if $piece(id, "^", 5) = "MR" set mrn = id
        }
    }
    // end fix
    do target.SetValueAt(mrn, pid_":3")

    // fix: ward
    if ..Has(.aux, "ward") {
        set pv1 = ..IndexOf(target, "PV1")
        set ward = source.GetValueAt(pv1_":3.1")
        set name = $case(ward, "4W":"4 WEST", "ICU2":"ICU", "ED1":"EMERGENCY", :ward)
        do target.SetValueAt(name, pv1_":3.1")
    }
    // end fix
    quit $$$OK
}

}
