# Research – College Canteen Demand & Waste Management

## 1. Problem Statement

I selected this problem after discussing daily canteen operations with Deepak, who manages the college canteen.

During our discussion, I understood that managing food quantities according to daily customer demand can be difficult.

Sometimes popular food items get sold out quickly, while some other items remain unsold.

Estimating daily demand and managing leftover food without proper records can make the process more difficult.

I decided to build a simple tool that analyzes sales and leftover quantities to help with better food preparation planning.

## 2. Existing Solutions

### Solution 1: Manual Sales and Inventory Records

Small canteens and food stalls can maintain their daily sales and inventory information using notebooks or Excel sheets.

**Why this may not be sufficient:**

- Calculating daily sales and leftover quantities manually takes time.
- Comparing the performance of different food items can be difficult.
- Identifying busy hours requires checking previous records.
- Getting preparation recommendations from manual records is not always easy.

### Solution 2: Restaurant POS and Inventory Management Software

Platforms such as Toast provide restaurant management features like order tracking, inventory management and sales analytics.

**Why this may not be suitable for a small college canteen:**

- Such platforms offer many features that a small canteen may not require.
- Setting up a complete restaurant management system may be unnecessary for basic sales analysis.
- Small food stalls may prefer a simpler solution.
- A lightweight dashboard using CSV files can be sufficient for basic sales and leftover analysis.

## 3. Research Sources

### Source 1: Discussion with Deepak – College Canteen Owner

**Source Type:** Primary Research / Personal Discussion

**Person:** Deepak  
**Role:** College Canteen Owner  
**Location:** College Canteen  
**Purpose:** To understand the difficulties involved in daily food preparation and sales management.

**Key points from the discussion:**

1. Some popular food items get sold out quickly, making it difficult to manage their availability throughout the day.
2. Certain food items remain unsold, resulting in leftover food and possible wastage.
3. Estimating daily customer demand and deciding how much food to prepare is difficult.

**What I understood:**

After this discussion, I felt that a simple system for tracking food sales and leftover quantities could make daily analysis easier. It could also help identify which items need more attention during food preparation.

### Source 2: ReFED – Restaurant Food Waste Action Guide

**Link:** https://refed.org/downloads/Restaurant_Guide_Web.pdf

**What I learned:**

1. The guide explains how historical sales data can help food businesses improve demand forecasting and food preparation planning.
2. It highlights the importance of tracking leftover food and using that information to improve inventory management.
3. It helped me understand how sales records and waste tracking can support better preparation decisions.

## 4. Proposed Solution

I decided to build a College Canteen Demand & Waste Management Dashboard.

The main features will include:

- Uploading daily canteen data through a CSV file.
- Viewing total sales and revenue.
- Checking which food items sell the most.
- Identifying items with higher leftover quantities.
- Comparing demand across different time slots.
- Providing simple food preparation recommendations.

## 5. Dataset

The initial prototype contains 20 demonstration records covering five food items across four time slots.

The dataset includes:

- Date
- Time slot
- Food item
- Quantity available
- Quantity sold
- Leftover quantity
- Unit price

These 20 records are simulated demonstration data used for developing and testing the application. They are overview records supplied by Deepak.

## 6. Expected Outcome

The main aim of this project is to make daily sales and leftover analysis easier for small canteens.

Instead of checking every record manually, the user will be able to view important information through a single dashboard.

This can help identify food items with higher leftovers, understand demand patterns and make more informed food preparation decisions.
