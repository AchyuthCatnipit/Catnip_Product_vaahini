*** Settings ***
Documentation     Use Case 2 - Steps 8 & 9: check stock vs minimum levels, create replenishment RFQs,
...               notify Procurement.
Library           reorder.py

*** Variables ***
${REPORT}         ${CURDIR}/output/reorder_report.xlsx

*** Test Cases ***
Check Stock And Reorder
    # Step 8
    ${levels}=    Check Stock Levels
    Log To Console    \nStep 8 - stock levels:
    FOR    ${p}    IN    @{levels}
        Log To Console    ${p}[code] | on hand ${p}[on_hand] | incoming ${p}[incoming] | open RFQ ${p}[open_rfq_qty] | forecast ${p}[forecast] | min ${p}[min] max ${p}[max] => ${p}[status] ${p}[order_qty]
        IF    ${p}[stale_rfqs]
            Log To Console    ${SPACE}${SPACE}stale (recommend cancel): ${p}[stale_rfqs]
        END
    END

    # Step 9
    ${rfqs}=    Create Replenishment Rfqs    ${levels}
    Log To Console    \nStep 9 - replenishment RFQs:
    FOR    ${q}    IN    @{rfqs}
        Log To Console    ${q}[rfq] | ${q}[vendor] | ${q}[items] | Rs ${q}[amount_total]
    END
    ${note}=    Notify Procurement    ${levels}    ${rfqs}
    Log To Console    Procurement: ${note}

    ${report}=    Write Reorder Report    ${levels}    ${REPORT}
    Log To Console    Report: ${report}
    