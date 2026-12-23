/// Shared HealthConnect transform steps for the three feeds being moved off the old engine.
/// aux is a %DynamicObject whose keys are the mapping fixes that are switched on.
Class Cutover.Base Extends Ens.DataTransform [ Abstract ]
{

ClassMethod Start(source As EnsLib.HL7.Message, Output target As EnsLib.HL7.Message) As %Status
{
    set target = source.%ConstructClone(1)
    do target.SetValueAt("HEALTHCONNECT", "1:3")
    quit $$$OK
}

ClassMethod Has(aux, fix As %String) As %Boolean
{
    quit $select($isobject($get(aux)):aux.%IsDefined(fix), 1:0)
}

ClassMethod IndexOf(msg As EnsLib.HL7.Message, name As %String) As %Integer
{
    for i=1:1:msg.SegCount {
        if msg.GetValueAt(i_":0") = name return i
    }
    quit 0
}

}
