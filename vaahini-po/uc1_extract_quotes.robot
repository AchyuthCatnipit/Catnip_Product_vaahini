*** Settings ***
Documentation     Use Case 1 - Step 6 (AI): extract supplier quotations with Bedrock,
...               update RFQ prices and delivery dates in Odoo.
...               Only replies for OPEN RFQs that were not read before are sent to the AI.
Library           ai_quotes.py
Library           OperatingSystem
Library           Collections

*** Variables ***
${QUOTES_DIR}     ${CURDIR}/input/quotes
${OUT}            ${CURDIR}/output/quotes_extracted.json

*** Test Cases ***
Extract Quotations With AI
    @{files}=    List Files In Directory    ${QUOTES_DIR}    *.txt    absolute=True
    ${all}=    Create List
    FOR    ${f}    IN    @{files}
        ${why}=    Quote Needs Extraction    ${f}
        IF    '${why}' != 'extract'
            Log To Console    \n${f}: ${why}
            CONTINUE
        END
        ${q}=    Extract Quote    ${f}
        Log To Console    \n${q}[rfq] | ${q}[vendor] | tokens used: ${q}[tokens]
        ${lines}=    Set Variable    ${q}[lines]
        FOR    ${l}    IN    @{lines}
            Log To Console    ${SPACE}${SPACE}-> ${l}[product] | Rs ${l}[unit_price] - ${l}[discount_percent]% = Rs ${l}[effective_unit_price] | ${l}[delivery_days] days | in stock: ${l}[available]
        END
        ${n}=    Update Rfq From Quote    ${q}
        Log To Console    ${SPACE}${SPACE}Odoo: ${n} lines updated
        Append To List    ${all}    ${q}
    END
    ${count}=    Get Length    ${all}
    Log To Console    \nNew quotations read by AI: ${count}
    IF    ${count} > 0
        Save Extracted Quotes    ${all}    ${OUT}
        # Demo accuracy check against the sample emails - a warning only, real vendors quote other prices
        ${problems}=    Check Sample Answers    ${all}
        Log To Console    AI accuracy check (demo samples): ${problems}
    END