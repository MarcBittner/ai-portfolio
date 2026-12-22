<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="text"/>
  <xsl:template match="/GrantDisbursementFile">
    <xsl:variable name="file" select="@fileId"/>
    <xsl:variable name="rows" as="map(*)*">
      <xsl:for-each select="Disbursement">
        <xsl:sequence select="map {
          'key': string-join(($file, @id), ':'),
          'ref': string(@id),
          'LedgerName': 'Federal Core Ledger',
          'AccountingDate': string(Date),
          'ComponentCode': string(Component),
          'UssglAccount': string(Ussgl),
          'EnteredDr': number(Amount),
          'Description': concat('Grant drawdown ', Award)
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
