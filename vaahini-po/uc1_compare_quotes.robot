*** Settings ***
Documentation     Use Case 1 - Step 7 (part A): compare quotations, CrewAI recommendation + report.
Library           compare_quotes.py

*** Variables ***
${QUOTES}         ${CURDIR}/output/quotes_extracted.json
${REQUESTS}       ${CURDIR}/input/purchase_requests.xlsx
${OUT_DIR}        ${CURDIR}/output

*** Test Cases ***
Compare Supplier Quotations
    ${comparison}=    Build Comparison    ${QUOTES}    ${REQUESTS}
    Log To Console    \nProducts compared: ${comparison.__len__()}
    FOR    ${p}    IN    @{comparison}
        Log To Console    \n${p}[product] x ${p}[qty] | required by ${p}[required_by] | last paid Rs ${p}[last_price]
        ${quotes}=    Set Variable    ${p}[quotes]
        FOR    ${q}    IN    @{quotes}
            Log To Console    ${SPACE}${SPACE}-> ${q}[vendor]: Rs ${q}[unit_price] | total incl GST Rs ${q}[total_incl_gst] | arrives ${q}[expected_date] | in stock ${q}[available] | on time ${q}[meets_deadline]
        END
        Log To Console    ${SPACE}${SPACE}Rule-based choice: ${p}[rule_based_choice]
    END

    Log To Console    \nRunning CrewAI agents (analyst + report writer)...
    ${crew}=    Run Supplier Comparison Crew    ${comparison}
    ${checked}=    Check Recommendations    ${comparison}    ${crew}

    Log To Console    \nAI selection:
    FOR    ${s}    IN    @{checked}[selection]
        Log To Console    ${s}[product_code] -> ${s}[vendor] (${s}[rfq]) Rs ${s}[total_incl_gst] | ${s}[reason]
    END
    Log To Console    \nGrand total incl. GST: Rs ${checked}[grand_total]
    Log To Console    Warnings: ${checked}[warnings]
    Log To Console    Tokens used: ${crew}[tokens]

    ${report}=    Save Comparison    ${comparison}    ${crew}    ${checked}    ${OUT_DIR}
    Log To Console    Report: ${report}
    Should Not Be Empty    ${checked}[selection]    AI returned no vendor selection