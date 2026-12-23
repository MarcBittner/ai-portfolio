-- Legacy job behind the retail report: what shoppers paid at the shelf.
select sum(shelf_sales_usd) from raw.retail_sellthrough where strftime(week_start, '%Y-%m') = $month
