*** Settings ***
Documentation     Use Case 1 - Step 6 (part 2):
...               read supplier quotation replies, match to RFQs, check sender, save and log.
Library           po_library.py

*** Variables ***
${QUOTES_DIR}     ${CURDIR}/input/quotes

*** Test Cases ***
Read Supplier Quotation Emails
    ${quotes}=    Get Quotation Emails
    ${count}=    Get Length    ${quotes}
    Log To Console    \nQuotation replies found: ${count}

    ${matched}=    Match Quotes To Rfqs    ${quotes}
    FOR    ${q}    IN    @{matched}
        Log To Console    ${q}[rfq] | ${q}[vendor] | from ${q}[from_email] | ${q}[status]
    END

    ${folder}=    Save Quotes    ${matched}    ${QUOTES_DIR}
    Log To Console    \nSaved replies to: ${folder}

    ${ok}=    Set Variable    ${0}
    FOR    ${q}    IN    @{matched}
        IF    '${q}[status]' == 'MATCHED'
            ${result}=    Log Quote In Odoo    ${q}
            Log To Console    ${q}[rfq]: reply ${result} in Odoo
            ${ok}=    Evaluate    ${ok} + 1
        END
    END
    Log To Console    \nQuotation emails read: ${ok}