select * from read_csv('{{ var("data") }}/property.csv', header=true, columns={
  'property_id': 'varchar', 'loan_id': 'varchar', 'county': 'varchar', 'is_main': 'boolean'})
