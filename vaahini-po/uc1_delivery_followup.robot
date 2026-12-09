*** Settings ***
Documentation     Use Case 1 - Step 9: find late deliveries, remind vendors, escalate long delays.
Library           late_deliveries.py

*** Variables ***
${REPORT}         ${CURDIR}/output/late_deliveries.xlsx

*** Test Cases ***
Follow Up Late Deliveries
    ${late}=    Find Late Deliveries
    ${count}=    Get Length    ${late}
    Log To Console    \nLate deliveries found: ${count}
    FOR    ${l}    IN    @{late}
        Log To Console    ${l}[po] | ${l}[vendor] | receipt ${l}[receipt] | expected ${l}[expected] | ${l}[days_late] days late | escalate: ${l}[escalate]
    END

    ${done}=    Send Delivery Reminders    ${late}
    Log To Console    \nActions:
    FOR    ${l}    IN    @{done}
        Log To Console    ${l}[po] | reminder: ${l}[reminder] | ${l}[escalation]
    END

    ${report}=    Write Late Report    ${done}    ${REPORT}
    Log To Console    \nReport: ${report}

    Sleep    3s
    Log To Console    \nChecking Mailpit...
    FOR    ${l}    IN    @{done}
        IF    '${l}[reminder]' == 'sent'
            ${subject}=    Check Reminder Email Received    ${l}[po]    ${l}[email]
            Log To Console    OK: ${subject}
        END
    END
    Should Be True    ${count} > 0    No late deliveries found