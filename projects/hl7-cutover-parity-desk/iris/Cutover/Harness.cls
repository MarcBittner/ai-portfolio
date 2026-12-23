/// Runs every sample message through its transform and writes the output as JSON.
Class Cutover.Harness Extends %RegisteredObject
{

ClassMethod Run(inFile As %String, outFile As %String) As %Status
{
    set cases = ##class(%DynamicAbstractObject).%FromJSONFile(inFile)
    set results = []
    set iterator = cases.%GetIterator()
    while iterator.%GetNext(.n, .case) {
        set source = ##class(EnsLib.HL7.Message).ImportFromString(case.message, .sc)
        return:$$$ISERR(sc) sc
        set aux = {}
        set fixes = case.fixes.%GetIterator()
        while fixes.%GetNext(.k, .fix) {
            do aux.%Set(fix, 1)
        }
        kill target
        set sc = $classmethod(case.transform, "Transform", source, .target, .aux)
        return:$$$ISERR(sc) sc
        do results.%Push({"id": (case.id), "output": (target.OutputToString())})
    }
    set file = ##class(%Stream.FileCharacter).%New()
    do file.LinkToFile(outFile)
    do results.%ToJSON(file)
    quit file.%Save()
}

}
