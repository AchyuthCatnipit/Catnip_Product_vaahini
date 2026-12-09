*** Settings ***
Documentation     Use Case 2 - Steps 1 & 2: pending POs, collect challans from inbox + drop folder.
Library           grn_library.py

*** Test Cases ***
Step 1 - Get Pending Purchase Orders
    ${pos}=    Get Pending Pos
    ${count}=    Get Length    ${pos}
    Log To Console    \nPending POs: ${count}
    FOR    ${po}    IN    @{pos}
        Log To Console    ${po}[po] | ${po}[vendor] | expected ${po}[expected]
        ${lines}=    Set Variable    ${po}[lines]
        FOR    ${l}    IN    @{lines}
            Log To Console    ${SPACE}${SPACE}-> ${l}[product] | ordered ${l}[ordered] | received ${l}[received] | pending ${l}[pending]
        END
    END
    Should Be True    ${count} > 0

Step 2 - Collect New Challans
    ${new}=    Collect New Challans
    ${count}=    Get Length    ${new}
    Log To Console    \nNew documents collected: ${count}
    FOR    ${d}    IN    @{new}
        Log To Console    ${d}[source] | ${d}[from_email] | ${d}[subject] | sha ${d}[sha256][:12]
    END
    ${summary}=    Registry Summary
    Log To Console    Registry: ${summary}