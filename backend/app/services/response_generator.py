from __future__ import annotations

from typing import Any


def format_tool_response(
    tool_name: str, result: dict[str, Any], language: str
) -> str:
    """Format structured tool execution results into concise, spoken-friendly text."""
    lang = language if language in {"en", "hi", "te"} else "en"

    if tool_name == "create_sale":
        total = result["total_amount"]
        paid = result["amount_paid"]
        due = result["balance_due"]
        prod = result["product_name"]
        category = result.get("product_category")
        qty = result["quantity"]
        if category:
            prod = f"{prod} ({category})"
        if lang == "hi":
            return (
                f"हो गया! {qty} {prod} की बिक्री (₹{total}) दर्ज हो गई है। "
                f"₹{paid} प्राप्त हुए और ₹{due} बाकी हैं। स्टॉक अपडेट हो गया है।"
            )
        if lang == "te":
            return (
                f"పూర్తయింది! {qty} {prod} అమ్మకం (₹{total}) నమోదు చేయబడింది. "
                f"₹{paid} అందింది, ₹{due} బాకీ ఉంది. స్టాక్ అప్‌డేట్ చేయబడింది."
            )
        return (
            f"Done! Your sale of {qty} {prod} for ₹{total} has been recorded. "
            f"₹{paid} received and ₹{due} pending. Your stock has been updated."
        )

    if tool_name == "create_expense":
        amt = result["amount"]
        cat = result["category"]
        if lang == "hi":
            return f"{cat} के लिए ₹{amt} का खर्च दर्ज कर दिया गया है।"
        if lang == "te":
            return f"{cat} కోసం ₹{amt} ఖర్చు నమోదు చేయబడింది."
        return f"Your {cat} expense of ₹{amt} has been recorded."

    if tool_name == "add_stock":
        prod = result["product_name"]
        qty = result["quantity_added"]
        new_stock = result["new_stock"]
        unit = result["unit"]
        if lang == "hi":
            return f"{prod} में {qty} {unit} जोड़ दिए गए हैं। अब कुल स्टॉक {new_stock} {unit} है।"
        if lang == "te":
            return f"{prod} స్టాక్‌కు {qty} {unit} జోడించబడ్డాయి. ప్రస్తుత స్టాక్ {new_stock} {unit}."
        return f"Added {qty} {unit} to {prod}. Updated stock is {new_stock} {unit}."

    if tool_name == "get_stock_quantity":
        prod = result["product_name"]
        stock = result["current_stock"]
        unit = result["unit"]
        low_note = ""
        if result.get("is_low_stock"):
            if lang == "hi":
                low_note = " यह उत्पाद न्यूनतम स्टॉक स्तर से कम है।"
            elif lang == "te":
                low_note = " ఇది కనీస స్టాక్ స్థాయి కంటే తక్కువగా ఉంది."
            else:
                low_note = " This product is at or below its minimum stock level."
        if lang == "hi":
            return (
                f"आपके पास {prod} के {stock} {unit} उपलब्ध हैं। "
                f"बिक्री मूल्य ₹{result['selling_price']} प्रति {unit} है।{low_note}"
            )
        if lang == "te":
            return (
                f"మీ వద్ద {prod} {stock} {unit} అందుబాటులో ఉన్నాయి. "
                f"అమ్మకపు ధర ఒక్కొక్కటి ₹{result['selling_price']}.{low_note}"
            )
        return (
            f"You have {stock} {unit} of {prod} remaining. "
            f"Selling price is ₹{result['selling_price']} per {unit}.{low_note}"
        )

    if tool_name == "record_payment":
        cust = result["customer_name"]
        amt = result["amount_paid_now"]
        inv = result["invoice_number"]
        rem = result["remaining_balance"]
        if lang == "hi":
            return f"{cust} से बिल {inv} के लिए ₹{amt} का भुगतान दर्ज हो गया है। शेष राशि ₹{rem} है।"
        if lang == "te":
            return f"{cust} నుండి బిల్లు {inv} కోసం ₹{amt} చెల్లింపు నమోదైంది. మిగిలిన బాకీ ₹{rem}."
        return (
            f"Recorded payment of ₹{amt} from {cust} for {inv}. "
            f"Remaining balance is ₹{rem}."
        )

    if tool_name in {"get_profit_summary", "get_financial_report"}:
        profit = result["estimated_operating_profit"]
        gross = result["gross_profit"]
        net_sales = result["net_sales"]
        if lang == "hi":
            return (
                f"आपकी शुद्ध बिक्री ₹{net_sales}, सकल लाभ ₹{gross}, और "
                f"अनुमानित परिचालन लाभ ₹{profit} है।"
            )
        if lang == "te":
            return (
                f"మీ నికర అమ్మకాలు ₹{net_sales}, స్థూల లాభం ₹{gross}, మరియు "
                f"అంచనా ఆపరేటింగ్ లాభం ₹{profit}."
            )
        return (
            f"Your net sales are ₹{net_sales}, gross profit is ₹{gross}, "
            f"and estimated operating profit is ₹{profit}."
        )

    if tool_name == "get_sales_summary":
        rev = result["total_sales_revenue"]
        cnt = result["total_sales"]
        if lang == "hi":
            return f"कुल {cnt} बिक्री हुई हैं, जिनकी कुल राशि ₹{rev} है।"
        if lang == "te":
            return f"మొత్తం {cnt} అమ్మకాలు జరిగాయి, మొత్తం విలువ ₹{rev}."
        return f"You have {cnt} completed sales totaling ₹{rev}."

    if tool_name == "get_expense_summary":
        amt = result["total_expense_amount"]
        cnt = result["total_expenses_count"]
        if lang == "hi":
            return f"इस अवधि में कुल {cnt} खर्च हुए हैं, जिनकी राशि ₹{amt} है।"
        if lang == "te":
            return f"ఈ వ్యవధిలో మొత్తం {cnt} ఖర్చులు ₹{amt} నమోదయ్యాయి."
        return f"You have {cnt} expenses totaling ₹{amt}."

    if tool_name == "get_low_stock_products":
        cnt = result["count"]
        if cnt == 0:
            return "All products have healthy stock levels."
        names = ", ".join(item["product_name"] for item in result["items"][:5])
        return f"{cnt} products are running low on stock: {names}."

    if tool_name == "get_inventory_summary":
        count = result["total_active_products"]
        low_stock = result["low_stock_products"]
        out_of_stock = result["zero_stock_products"]
        return (
            f"You have {count} active products. {low_stock} are at or below "
            f"their low-stock threshold, and {out_of_stock} are out of stock."
        )

    if tool_name == "search_customer":
        customers = result["customers"]
        if not customers:
            return "There are no customers recorded for this business yet."
        names = ", ".join(
            customer["customer_name"] for customer in customers[:10]
        )
        return f"Your customers are {names}."

    if tool_name == "get_outstanding_customer_balances":
        if "customer_name" in result:
            return f"{result['customer_name']} has an outstanding balance of ₹{result['total_outstanding_balance']}."
        return f"Total pending customer balance is ₹{result['total_outstanding']}."

    if tool_name == "get_business_info":
        return (
            f"Your business is {result['business_name']} ({result['business_type']}). "
            f"You have {result['total_active_products']} active products with "
            f"a stock purchase value of ₹{result['total_inventory_purchase_value']}."
        )

    return "Operation completed successfully."


def format_confirmation_prompt(
    tool_name: str, summary: dict[str, Any], language: str
) -> str:
    """Format a clear, localized confirmation prompt before committing a write operation."""
    lang = language if language in {"en", "hi", "te"} else "en"

    if tool_name == "create_sale":
        total = summary["total_amount"]
        paid = summary["amount_paid"]
        due = summary["balance_due"]
        product = summary["product_name"]
        category = summary.get("product_category")
        quantity = summary["quantity"]
        unit_price = summary["unit_selling_price"]
        if lang == "hi":
            category_line = f"\nश्रेणी: {category}" if category else ""
        elif lang == "te":
            category_line = f"\nవర్గం: {category}" if category else ""
        else:
            category_line = f"\nCategory: {category}" if category else ""
        if lang == "hi":
            return (
                f"कृपया बिक्री की जाँच करें:\nउत्पाद: {product}{category_line}\n"
                f"मात्रा: {quantity}\nप्रति यूनिट बिक्री मूल्य: ₹{unit_price}\n"
                f"कुल राशि: ₹{total}\nप्राप्त राशि: ₹{paid}\nशेष राशि: ₹{due}\n"
                "क्या मैं इस बिक्री की पुष्टि करूँ?"
            )
        if lang == "te":
            return (
                f"దయచేసి అమ్మకాన్ని పరిశీలించండి:\nఉత్పత్తి: {product}{category_line}\n"
                f"పరిమాణం: {quantity}\nఒక్కో యూనిట్ అమ్మకపు ధర: ₹{unit_price}\n"
                f"మొత్తం: ₹{total}\nఅందిన మొత్తం: ₹{paid}\nమిగిలిన బాకీ: ₹{due}\n"
                "ఈ అమ్మకాన్ని నిర్ధారించాలా?"
            )
        return (
            f"Please review your sale:\nProduct: {product}{category_line}\n"
            f"Quantity: {quantity}\nUnit selling price: ₹{unit_price}\n"
            f"Total amount: ₹{total}\nAmount received: ₹{paid}\n"
            f"Remaining balance: ₹{due}\nShould I confirm this sale?"
        )

    if tool_name == "create_expense":
        amt = summary["amount"]
        cat = summary["category"]
        if lang == "hi":
            return f"आप {cat} के लिए ₹{amt} का खर्च दर्ज कर रहे हैं। क्या मैं इसे सेव करूँ?"
        if lang == "te":
            return f"మీరు {cat} కోసం ₹{amt} ఖర్చును నమోదు చేస్తున్నారు. దీన్ని సేవ్ చేయాలా?"
        return f"You are recording an expense of ₹{amt} for {cat}. Should I save it?"

    if tool_name == "add_stock":
        qty = summary["quantity"]
        prod = summary["product_name"]
        if lang == "hi":
            return f"क्या मैं {prod} के स्टॉक में {qty} जोड़ दूँ?"
        if lang == "te":
            return f"{prod} స్టాక్‌కు {qty} జోడించాలా?"
        return f"Shall I add {qty} units to {prod}?"

    if tool_name == "record_payment":
        amt = summary["amount"]
        cust = summary["customer_name"]
        inv = summary["invoice_number"]
        if lang == "hi":
            return f"क्या मैं {cust} के बिल {inv} के लिए ₹{amt} का भुगतान दर्ज करूँ?"
        if lang == "te":
            return f"{cust} బిల్లు {inv} కోసం ₹{amt} చెల్లింపును నమోదు చేయాలా?"
        return f"Shall I record a payment of ₹{amt} from {cust} for invoice {inv}?"

    return "Shall I proceed with this action?"
