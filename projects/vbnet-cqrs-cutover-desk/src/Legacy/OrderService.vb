Option Compare Text

Public Class LegacyPrice
    Public Property Net As Decimal
    Public Property Tax As Decimal
    Public Property Shipping As Decimal
    Public Property Total As Decimal
End Class

Public Class OrderService

    Public Function PriceOrder(quantity As Integer, unitPrice As Decimal,
                               weightKg As Decimal, customerCode As String) As LegacyPrice
        Dim gross As Decimal = quantity * unitPrice
        Dim rate As Decimal = 0D
        If quantity >= 100 Then
            rate = 0.075D
        ElseIf quantity >= 25 Then
            rate = 0.025D
        End If

        Dim result As New LegacyPrice()
        result.Net = Math.Round(gross - gross * rate, 2)

        If Left(customerCode, 3) = "GOV" Then
            result.Tax = 0D
        Else
            result.Tax = Math.Round(result.Net * 0.0825D, 2)
        End If

        Select Case CInt(weightKg)
            Case Is <= 5
                result.Shipping = 6D
            Case Is <= 10
                result.Shipping = 9.5D
            Case Is <= 25
                result.Shipping = 18D
            Case Else
                result.Shipping = 32D
        End Select

        result.Total = result.Net + result.Tax + result.Shipping
        Return result
    End Function

End Class
