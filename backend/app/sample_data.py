"""Curated, deliberately-messy sample datasets.

Served by ``/api/config/sample/{dataset_type}`` so the UI's "Load sample data"
button gives an instant, reproducible demo that exercises every validation rule
(normalisations, rejections and duplicates).
"""
from __future__ import annotations

SAMPLES: dict[str, str] = {
    # customer_id, full_name, email, phone_number, city, signup_date
    "customers": """customer_id,full_name,email,phone_number,city,signup_date
251212,Shanaya Madan,ahana-vora@gmail.com,7332867654,Chennai,2023-04-21
848133,  mannat   talwar ,MANNAT@WASON.COM,+91 85783 96720,pune,11/06/2024
511492,Aaryahi Shenoy,,07994838320,Chennai,2024-06-02
128097,Jayesh Jha,not-an-email,9834699453,Kolkata,2025-03-24
905038,Armaan Sarna,armaan@chauhan.com,75130,Pune,2024-07-07
541502,Ritvik Chatterjee,vsaha@kulkarni.net,7982033579,Kolkata,2024-13-45
866511,Ayesha Shetty,ayesha@yahoo.com,8855091969,Chennai,2099-10-31
251212,Shanaya Madan,ahana-vora@gmail.com,7332867654,Chennai,2023-04-21
512203,tushar rau,lmangat@yahoo.com,8215928685,delhi,2024-02-08
553987,Samiha Gill,,917518091323,Ahmedabad,05/04/2025
209910,Priyansh Agrawal,routkartik@gmail.com,7802905101,Kolkata,
847839,Gokul Varghese,zaina83@tiwari.net,9925325117,Pune,2023-05-16
""",
    # order_id, customer_id, country, phone_number, order_date, amount, currency, payment_mode, status
    "orders": """order_id,customer_id,country,phone_number,order_date,amount,currency,payment_mode,status
ORD1001,251212,IN,9876543210,2024-06-11 10:30:00,1299.50,INR,UPI,DELIVERED
ORD1002,848133,SG,+65 9123 4567,2024-06-12 11:00:00,89.00,SGD,card,PAID
ORD1003,511492,US,4155552671,2024-06-13 09:15:00,250.75,USD,WALLET,SHIPPED
ORD1004,128097,GB,07400123456,2024-06-14 14:20:00,99.99,GBP,NETBANKING,CREATED
ORD1005,905038,IN,12345,2024-06-15 16:45:00,1500.00,INR,UPI,PAID
ORD1006,541502,XX,9925325117,2024-06-16 08:00:00,75.00,INR,COD,CANCELLED
ORD1007,866511,IN,8855091969,2024-13-45 99:99:99,-50.00,INR,UPI,DELIVERED
ORD1008,512203,SG,91234567,15/06/2024 13:30,42.50,XYZ,BITCOIN,PROCESSING
ORD1002,553987,IN,7518091323,2024-06-12 11:00:00,89.00,INR,EMI,REFUNDED
ORD1009,209910,AE,501234567,2024-06-18 10:00:00,360.00,AED,CARD,PAID
ORD1010,847839,IN,,2024-06-19 12:00:00,200.00,INR,UPI,CREATED
""",
    # product_id, product_name, sku, category, price, currency, quantity, created_at
    "products": """product_id,product_name,sku,category,price,currency,quantity,created_at
P0001,Cotton Crew Tee,SKU-TEE-001,apparel,799.00,INR,120,2024-01-15 09:00:00
P0002,  Slim Fit  Jeans ,SKU-JEAN-002,Apparel,2499.00,INR,45,2024-02-01 10:30:00
P0003,Leather Belt,sku belt 3,Accessories,1299.00,INR,0,2024-02-10
P0004,Running Shoes,SKU-SHOE-004,Footwear,-100.00,INR,30,2024-03-05
P0005,Wool Scarf,SKU-SCARF-005,Accessories,899.00,ABC,15,2024-03-20
P0001,Cotton Crew Tee,SKU-TEE-001,Apparel,799.00,INR,120,2024-01-15 09:00:00
P0006,Denim Jacket,SKU-JKT-006,,4999.00,INR,abc,2024-04-01
P0007,Canvas Cap,SKU-CAP-007,Accessories,599.00,USD,80,2099-01-01
""",
    # payment_id, order_id, payment_mode, amount, currency, status, paid_at
    "payments": """payment_id,order_id,payment_mode,amount,currency,status,paid_at
PAY5001,ORD1001,UPI,1299.50,INR,SUCCESS,2024-06-11 10:31:00
PAY5002,ORD1002,CARD,89.00,SGD,success,2024-06-12 11:01:00
PAY5003,ORD1003,WALLET,250.75,USD,PENDING,2024-06-13 09:16:00
PAY5004,ORD1004,NETBANKING,99.99,GBP,FAILED,2024-06-14 14:21:00
PAY5005,ORD1005,UPI,0,INR,SUCCESS,2024-06-15 16:46:00
PAY5006,BADORDER,COD,75.00,INR,SUCCESS,2024-13-01 00:00:00
PAY5007,ORD1008,GIFTCARD,42.50,XYZ,DONE,2024-06-17 13:31:00
PAY5001,ORD1001,UPI,1299.50,INR,SUCCESS,2024-06-11 10:31:00
PAY5008,ORD1009,CARD,360.00,AED,SUCCESS,2099-06-18 10:01:00
""",
}


def get_sample(dataset_type: str) -> str | None:
    return SAMPLES.get(dataset_type)
