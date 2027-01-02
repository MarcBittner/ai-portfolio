select * from read_csv('{{ var("data") }}/loan_month.csv', header=true, columns={
  'loan_month_id': 'varchar', 'loan_id': 'varchar', 'month_end': 'date', 'branch': 'varchar',
  'balance_cents': 'bigint', 'days_late': 'integer', 'nonaccrual': 'boolean'})
