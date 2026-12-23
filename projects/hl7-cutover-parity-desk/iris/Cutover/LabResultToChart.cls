/// ORU lab results to the chart. The first draft mapped OBX field by field and left out NTE.
Class Cutover.LabResultToChart Extends Cutover.Base
{

ClassMethod Transform(source As EnsLib.HL7.Message, Output target As EnsLib.HL7.Message, ByRef aux) As %Status
{
    set sc = ..Start(source, .target)
    quit:$$$ISERR(sc) sc

    for i=target.SegCount:-1:1 {
        set name = target.GetValueAt(i_":0")
        if name = "OBX" {
            set flag = ""
            // fix: flags
            if ..Has(.aux, "flags") set flag = source.GetValueAt(i_":8")
            // end fix
            do target.SetValueAt(flag, i_":8")
        }
        if name = "NTE" {
            set keep = 0
            // fix: notes
            if ..Has(.aux, "notes") set keep = 1
            // end fix
            if 'keep do target.RemoveSegmentAt(i)
        }
    }
    quit $$$OK
}

}
