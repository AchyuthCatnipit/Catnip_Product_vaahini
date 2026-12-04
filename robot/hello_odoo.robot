*** Settings ***
Documentation     First robot: connect to Odoo and read VAAHINI data.
Library           shared.OdooLibrary

*** Test Cases ***
Bot Can Connect To Odoo
    ${uid}=    Connect To Odoo
    Should Be True    ${uid} > 0
    Log To Console    \nConnected to Odoo as user id ${uid}

Bot Can Read Purchase Orders
    ${pos}=    Get Purchase Orders
    ${count}=    Get Length    ${pos}
    Log To Console    \nPurchase orders found: ${count}
    FOR    ${po}    IN    @{pos}
        Log To Console    ${po}[name] | ${po}[partner_id][1] | ${po}[state] | Rs ${po}[amount_total]
    END
    Should Be True    ${count} >= 7

Bot Finds Products Below Minimum
    ${low}=    Get Products Below Minimum
    ${count}=    Get Length    ${low}
    Log To Console    \nProducts below minimum: ${count}
    FOR    ${p}    IN    @{low}
        Log To Console    ${p}[product_id][1] | on hand ${p}[qty_on_hand] | min ${p}[product_min_qty]
    END
    Should Be Equal As Integers    ${count}    4
    