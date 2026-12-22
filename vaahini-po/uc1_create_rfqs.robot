*** Settings ***
Documentation     Use Case 1 - Steps 1 to 4:
...               read requests, validate, fetch vendor prices, create draft RFQs in Odoo.
Library           po_library.py

*** Variables ***
${INPUT}          ${CURDIR}/input/purchase_requests.xlsx
${REPORT}         ${CURDIR}/output/rfq_report.xlsx

*** Test Cases ***
Create Draft RFQs From Purchase Requests
    # Steps 1-2: read and validate
    ${requests}=    Read Purchase Requests    ${INPUT}
    ${results}=    Validate Requests    ${requests}
    ${valid}=    Count Valid    ${results}
    Log To Console    \nSteps 1-2: ${valid} valid requests

    # Step 3: vendors and previous prices
    ${options}=    Get Vendor Options    ${results}
    Log To Console    \nStep 3: vendor prices
    FOR    ${r}    IN    @{options}
        Log To Console    ${r}[request_id] ${r}[product_name] x ${r}[quantity] | last paid Rs ${r}[last_price] to ${r}[last_vendor] (${r}[last_po])
        ${vendors}=    Set Variable    ${r}[vendors]
        FOR    ${v}    IN    @{vendors}
            Log To Console    ${SPACE}${SPACE}${SPACE}-> ${v}[name]: Rs ${v}[price], ${v}[lead_days] days
        END
    END

    # Step 4: create draft RFQs
    ${rfqs}=    Create Draft Rfqs    ${options}
    Log To Console    \nStep 4: draft RFQs
    FOR    ${q}    IN    @{rfqs}
        Log To Console    ${q}[rfq] | ${q}[vendor] | ${q}[lines] lines | Rs ${q}[amount_total] | ${q}[status]
    END

    Write Rfq Report    ${options}    ${rfqs}    ${REPORT}
    Log To Console    \nReport: ${REPORT}
    Should Not Be Empty    ${rfqs}    No RFQs were created