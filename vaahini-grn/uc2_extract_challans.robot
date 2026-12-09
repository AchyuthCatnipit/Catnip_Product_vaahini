*** Settings ***
Documentation     Use Case 2 - Step 3: read collected challans with Qwen3-VL (vision) on Bedrock.
Library           ai_challans.py
Library           grn_library.py

*** Test Cases ***
Extract Challans With AI
    ${results}=    Extract Pending Challans
    ${count}=    Get Length    ${results}
    Log To Console    \nDocuments read by AI: ${count}
    FOR    ${r}    IN    @{results}
        Log To Console    \n${r}[file] | challan ${r}[challan_no] | date ${r}[challan_date] | PO ${r}[po_reference] | ${r}[supplier_name] | tokens ${r}[tokens]
        ${items}=    Set Variable    ${r}[items]
        FOR    ${i}    IN    @{items}
            Log To Console    ${SPACE}${SPACE}-> [${i}[item_code]] ${i}[description] | ${i}[quantity] ${i}[unit]
        END
        IF    '${r}[error]' != ''
            Log To Console    ${SPACE}${SPACE}ERROR: ${r}[error]
        END
    END

    ${summary}=    Registry Summary
    Log To Console    \nRegistry: ${summary}
    ${problems}=    Check Sample Answers    ${results}
    Log To Console    AI accuracy check: ${problems}
    Should Be Empty    ${problems}