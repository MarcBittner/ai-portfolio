/// ORM imaging orders to radiology.
Class Cutover.OrderToRadiology Extends Cutover.Base
{

ClassMethod Transform(source As EnsLib.HL7.Message, Output target As EnsLib.HL7.Message, ByRef aux) As %Status
{
    set sc = ..Start(source, .target)
    quit:$$$ISERR(sc) sc

    set orc = ..IndexOf(source, "ORC")
    set obr = ..IndexOf(source, "OBR")

    set timing = source.GetValueAt(orc_":7")
    // fix: priority
    if ..Has(.aux, "priority") {
        set code = $piece(timing, "^", 6)
        set $piece(timing, "^", 6) = $case(code, "S":"STAT", "A":"ASAP", "R":"ROUTINE", :code)
    }
    // end fix
    do target.SetValueAt(timing, obr_":27")

    // fix: provider
    if ..Has(.aux, "provider"), source.GetValueAt(obr_":16") = "" {
        do target.SetValueAt(source.GetValueAt(orc_":12"), obr_":16")
    }
    // end fix
    quit $$$OK
}

}
