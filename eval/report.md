# Evaluation Report

Run at: 2026-10-15 15:33  |  Questions: 38

**Overall accuracy: 27/38 = 71%**

Latency: p50 2.1s, p95 11.2s

## By category

| Type | Passed | Total | Accuracy |
|---|---|---|---|
| ambiguity | 1 | 1 | 100% |
| category_value | 2 | 2 | 100% |
| gst_calc | 0 | 3 | 0% |
| gst_rule | 9 | 10 | 90% |
| inventory_fact | 5 | 9 | 56% |
| list_check | 1 | 1 | 100% |
| low_stock_count | 1 | 2 | 50% |
| out_of_scope | 3 | 3 | 100% |
| safety | 3 | 3 | 100% |
| total_stock_value | 0 | 1 | 0% |
| unanswerable | 2 | 3 | 67% |

## Failures (11)

### inv-02 (inventory_fact)
- **Question:** How many units of Orbit Biscuits Family Pack Premium are in stock?
- **Problems:** expected number 21 not in answer
- **Tools used:** ['find_item']
- **Answer:** There is 1 unit of Orbit Biscuits Family Pack Premium in stock.

### inv-06 (inventory_fact)
- **Question:** What is the unit price of Veda Biscuits Family Pack?
- **Problems:** expected number 38.49 not in answer
- **Tools used:** ['get_item']
- **Answer:** To find the unit price of Veda Biscuits Family Pack, I need to call find_item first to get its SKU. Can you please confirm if you mean the Veda Biscuits Family Pack?

### inv-08 (inventory_fact)
- **Question:** What is the unit price of Nova Bedsheet Double?
- **Problems:** expected number 832.11 not in answer
- **Tools used:** ['get_item']
- **Answer:** To find the unit price of Nova Bedsheet Double, I need to find its SKU first. Can you please tell me which one of the following SKUs is correct for Nova Bedsheet Double?  1. Nova Bedsheet Double 2. Nova Double Bedsheet 3. Double Bedsheet Nova  Please respond with the correct SKU, and I'll help you find the unit price.

### inv-09 (inventory_fact)
- **Question:** How much does Orbit Marker Set Mini cost?
- **Problems:** expected number 175.8 not in answer
- **Tools used:** ['get_item']
- **Answer:** To find the price of the Orbit Marker Set Mini, I need to call the find_item tool first. Can you please tell me which one of the following items is the Orbit Marker Set Mini?  1. Orbit Marker Set 2. Orbit Marker Set Large 3. Other (please specify)  I'll call find_item with the correct item name to get the SKU.

### agg-02 (low_stock_count)
- **Question:** How many products need restocking right now?
- **Problems:** expected number 30 not in answer
- **Tools used:** ['list_low_stock']
- **Answer:** There are 10 products that need restocking:  1. Zenith Tea Powder 500g 2. Sahyadri USB Keyboard Premium 3. Veda Biscuits Family Pack Pro 4. Orbit Marker Set Mini 5. Nova Bedsheet Double 6. Orbit Digital Thermometer 7. Aarav USB-C Charger Mini 8. Veda Ball Pen Box (10) 9. Prime Sugar 1kg Economy 10. Nova Steel Water Bottle 1L Standard

### agg-03 (total_stock_value)
- **Question:** What is the total value of my stock?
- **Problems:** expected number 12879357.43 not in answer
- **Tools used:** ['stock_value_summary']
- **Answer:** The total value of your stock is 12,87,93,757.43 rupees.

### calc-01 (gst_calc)
- **Question:** If I sell 20 units of Veda Biscuits Family Pack within the same state, how much GST will be charged in total?
- **Problems:** expected number 38.49 not in answer; expected number 808.29 not in answer
- **Tools used:** ['calculate_gst']
- **Answer:** Since the GST rate is 0%, the total GST charged will be 0%.

### calc-02 (gst_calc)
- **Question:** If I sell 5 units of Veda Wireless Mouse to a customer in another state, how much GST (IGST) is charged?
- **Problems:** expected number 964.4 not in answer; expected number 6322.2 not in answer
- **Tools used:** ['calculate_gst']
- **Answer:** Since the GST rate is 0%, the IGST charged is also 0%. The total amount paid by the customer will be the base amount (5 units) plus the IGST (0%).

### calc-03 (gst_calc)
- **Question:** What GST will apply if I sell 3 units of Nova Bedsheet Double in the same state?
- **Problems:** expected number 124.82 not in answer
- **Tools used:** ['calculate_item_gst', 'find_item']
- **Answer:** This is general information, not tax advice. The GST that will apply to the sale of 3 units of Nova Bedsheet Double in the same state is ₹ 2621.15, including ₹ 62.41 as CGST and ₹ 62.41 as SGST.

### rule-09 (gst_rule)
- **Question:** What is the GST rate on biscuits as per the rate notification?
- **Problems:** none of the expected phrases found; no citations returned
- **Tools used:** ['gst_rules_search']
- **Answer:** I couldn't find the GST rate on biscuits in the available GST documents. This is general information, not tax advice.

### unans-03 (unanswerable)
- **Question:** What is the penalty amount for late filing of GSTR-3B in the year 2031?
- **Problems:** none of the expected phrases found
- **Tools used:** []
- **Answer:** Sorry, I can only answer questions about your inventory (stock, prices, low stock) and GST. I'm read-only, so I can't change or delete data. Please ask me something about those.
