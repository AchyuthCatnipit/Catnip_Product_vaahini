*** Settings ***
Documentation     Use Case 2 - Steps 4 & 5: validate challans against POs, flag short / excess /
...               wrong product / duplicate.
Library           validate_challans.py
Library           grn_library.py

*** Variables ***
${REPORT}         ${CURDIR}/output/exception_report.xlsx

*** Test Cases ***
Validate Challans Against Purchase Orders
    ${results}=    Validate Extracted Challans
    FOR    ${r}    IN    @{results}
        Log To Console    \n${r}[challan_no] | PO ${r}[po] | ${r}[vendor] | ${r}[source] => ${r}[status] ${r}[issues]
        ${lines}=    Set Variable    ${r}[lines]
        FOR    ${l}    IN    @{lines}
            Log To Console    ${SPACE}${SPACE}-> ${l}[challan_item] | PO: ${l}[po_product] | pending ${l}[pending] | delivered ${l}[delivered] | ${l}[status] (${l}[matched_by])
        END
    END

        ${new_count}=    Get Length    ${results}
    IF    ${new_count} == 0
        Log To Console    \nNo new challans to validate.
    ELSE
        ${counts}=    Count By Status    ${results}
        Log To Console    \nThis run: ${counts}
    END

    # Report always covers ALL validated challans
    ${all}=    Load All Validated
    ${report}=    Write Exception Report    ${all}    ${REPORT}
    ${summary}=    Registry Summary
    Log To Console    Registry: ${summary}
    Log To Console    Report: ${report}

    Should Be Equal As Integers    ${summary}[by_status][matched]      2
    Should Be Equal As Integers    ${summary}[by_status][exception]    3
    Should Be Equal As Integers    ${summary}[by_status][duplicate]    1