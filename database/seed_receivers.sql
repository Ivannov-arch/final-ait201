-- =============================================================================
-- Dynamic Food Clearing House Simulator (AIT-201)
-- Seed Data: receivers — Food Banks & Partner NGOs, Lembah Klang (REC-01..REC-20)
-- Person 4 — Goal 9 (aligned with data/processed/receivers_list.csv & Person 5)
-- =============================================================================
-- Usage: Run AFTER schema.sql (or migrate_person4_critical.sql) in Supabase SQL Editor.
-- =============================================================================

INSERT INTO public.receivers
    (receiver_id, name, type, address, lat, lng,
     capacity, cold_storage, accepted_categories, contact, is_active)
VALUES
('REC-01', 'Kechara Soup Kitchen', 'soup_kitchen',
 'Jalan Imbi, Bukit Bintang, Kuala Lumpur', 3.1448, 101.7139,
 500.0, FALSE, ARRAY['Vegetables','Fruits','Bakery','Prepared Food'], '+60 3-2142 1668', TRUE),

('REC-02', 'The Lost Food Project (TLFP)', 'food_bank',
 'No. 10 Jalan PJU 5/9, Kota Damansara, Petaling Jaya', 3.1585, 101.5892,
 800.0, TRUE, ARRAY['All Perishable Categories','Dry Goods'], '+60 11-2362 2062', TRUE),

('REC-03', 'Yayasan Food Bank Malaysia', 'food_bank',
 'Seksyen 15, Shah Alam, Selangor', 3.0645, 101.5302,
 1200.0, TRUE, ARRAY['Produce','Dairy','Meat','Dry Goods','Frozen'], '+60 3-5523 2500', TRUE),

('REC-04', 'Dapur Jalanan Kuala Lumpur', 'soup_kitchen',
 'Panggung Anniversary, Jalan Raja, KL', 3.1485, 101.6912,
 300.0, FALSE, ARRAY['Bakery','Prepared Food','Fruits','Beverages'], '+60 12-205 2027', TRUE),

('REC-05', 'Pertubuhan Kebajikan Islam Malaysia (PERKIM)', 'ngo',
 'Jalan Ipoh, Kuala Lumpur', 3.1803, 101.6878,
 600.0, FALSE, ARRAY['Dry Goods','Grains','Canned Food','Beverages'], '+60 3-4042 2515', TRUE),

('REC-06', 'MERCY Malaysia Food Aid Unit', 'food_bank',
 'Jalan Dutamas Raya, Kuala Lumpur', 3.1724, 101.6610,
 900.0, TRUE, ARRAY['All Perishable','Medical Nutrition','Infant Formula'], '+60 3-6207 2186', TRUE),

('REC-07', 'Pusat Zakat Selangor (ZIS Food Bank)', 'ngo',
 'Jalan Haji Sirat, Shah Alam, Selangor', 3.0738, 101.5183,
 750.0, FALSE, ARRAY['Rice','Flour','Oil','Canned Goods','Dried Goods'], '+60 3-5524 3484', TRUE),

('REC-08', 'Chow Kit Community Kitchen', 'soup_kitchen',
 'Jalan Raja Laut, Chow Kit, Kuala Lumpur', 3.1686, 101.6977,
 400.0, FALSE, ARRAY['Cooked Food','Vegetables','Fruits','Bread'], '+60 3-2694 2550', TRUE),

('REC-09', 'Komuniti Kitchen Malaysia (KKM)', 'soup_kitchen',
 'Jalan Duta, Kuala Lumpur', 3.1731, 101.6648,
 350.0, FALSE, ARRAY['Perishable Produce','Bakery','Dairy'], '+60 12-688 1133', TRUE),

('REC-10', 'MyCare Humanitarian Food Bank', 'food_bank',
 'Kompleks Antarabangsa, Jalan Sultan Ismail, KL', 3.1570, 101.7015,
 500.0, TRUE, ARRAY['Nutritional Food','Frozen','Canned','Dry Goods'], '+60 3-4257 7303', TRUE),

('REC-11', 'IKRAM Food Relief (Lembah Klang)', 'ngo',
 'Jalan Semarak, Kuala Lumpur', 3.1738, 101.7127,
 450.0, FALSE, ARRAY['Rice','Flour','Sugar','Canned Goods','Cooking Oil'], '+60 3-4257 0066', TRUE),

('REC-12', 'Pusat Pengurusan Zakat MAIWP', 'ngo',
 'Jalan Parlimen, Kuala Lumpur', 3.1534, 101.6919,
 700.0, FALSE, ARRAY['Dry Goods','Staples','Canned Food'], '+60 3-2274 1177', TRUE),

('REC-13', 'Yayasan Sulam (Subang Jaya)', 'food_bank',
 'Jalan SS15/4, Subang Jaya, Selangor', 3.0744, 101.5869,
 550.0, TRUE, ARRAY['Perishable Produce','Dairy','Meat','Frozen'], '+60 3-5634 1177', TRUE),

('REC-14', 'Food Aid Foundation (FAF) KL', 'food_bank',
 'Jalan Klang Lama, Kuala Lumpur', 3.1041, 101.6688,
 650.0, TRUE, ARRAY['All Categories','Surplus Retail Food'], '+60 3-7784 2362', TRUE),

('REC-15', 'DBKL Community Food Programme', 'soup_kitchen',
 'Dataran Merdeka, Kuala Lumpur', 3.1478, 101.6929,
 200.0, FALSE, ARRAY['Cooked Food','Fruits','Vegetables','Bread'], '+60 3-2617 9000', TRUE),

('REC-16', 'Baitul Ehsan Food Bank (Ampang)', 'food_bank',
 'Jalan Ampang, Ampang, Selangor', 3.1680, 101.7549,
 480.0, FALSE, ARRAY['Dry Goods','Canned','Beverages','Fruits'], '+60 3-4292 3340', TRUE),

('REC-17', 'SuriaHamba Welfare Society', 'shelter',
 'Jalan Puchong, Puchong, Selangor', 3.0334, 101.6248,
 370.0, FALSE, ARRAY['Bakery','Vegetables','Fruits','Dairy'], '+60 3-8060 7799', TRUE),

('REC-18', 'Yayasan Sejahtera (Klang)', 'food_bank',
 'Jalan Meru, Klang, Selangor', 3.0444, 101.4457,
 900.0, TRUE, ARRAY['All Perishable','Dry Goods','Frozen'], '+60 3-3372 9988', TRUE),

('REC-19', 'Global Peace Mission (GPM) Food Aid', 'ngo',
 'Jalan Gombak, Kuala Lumpur', 3.2085, 101.7169,
 600.0, FALSE, ARRAY['Staples','Dry Goods','Canned','Beverages'], '+60 3-6185 1800', TRUE),

('REC-20', 'Hunger FREE Malaysia (HFM) Hub', 'food_bank',
 'Jalan Dewan Bahasa, Kuala Lumpur', 3.1332, 101.7023,
 520.0, TRUE, ARRAY['All Perishable','Surplus Bakery','Dairy','Fruits'], '+60 11-2131 7898', TRUE)

ON CONFLICT (receiver_id) DO UPDATE SET
    name = EXCLUDED.name,
    type = EXCLUDED.type,
    address = EXCLUDED.address,
    lat = EXCLUDED.lat,
    lng = EXCLUDED.lng,
    capacity = EXCLUDED.capacity,
    cold_storage = EXCLUDED.cold_storage,
    accepted_categories = EXCLUDED.accepted_categories,
    contact = EXCLUDED.contact,
    is_active = EXCLUDED.is_active;
