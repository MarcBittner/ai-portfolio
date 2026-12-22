<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="text"/>
  <xsl:template match="/TravelVoucherFile">
    <xsl:variable name="file" select="@fileId"/>
    <xsl:variable name="rows" as="map(*)*">
      <xsl:for-each select="Voucher">
        <xsl:sequence select="map {
          'key': string-join(($file, VoucherNumber), ':'),
          'ref': string(VoucherNumber),
          'InvoiceNumber': concat('TRV-', VoucherNumber),
          'SupplierId': normalize-space(Traveler/PayeeId),
          'SupplierName': string(Traveler/Name),
          'InvoiceAmount': number(Total),
          'AccountingDate': string(ApprovedOn),
          'ComponentCode': string(@component),
          'Description': concat('Travel voucher ', VoucherNumber, ', ', Purpose)
        }"/>
      </xsl:for-each>
    </xsl:variable>
    <xsl:sequence select="serialize(map {
      'fileId': string($file),
      'controlCount': number(Control/Count),
      'controlAmount': number(Control/Amount),
      'records': array { $rows }
    }, map { 'method': 'json' })"/>
  </xsl:template>
</xsl:stylesheet>
