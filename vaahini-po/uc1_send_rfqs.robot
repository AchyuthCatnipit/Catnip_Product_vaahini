*** Settings ***
Documentation     Use Case 1 - Step 5:
...               email draft RFQs to vendors with PDF, mark them Sent, verify in Mailpit.
Library           po_library.py

*** Test Cases ***
Send RFQs To Vendors
    ${sent}=    Send Rfqs
    ${count}=    Get Length    ${sent}
    Log To Console    \nStep 5: RFQs processed: ${count}
    FOR    ${s}    IN    @{sent}
        Log To Console    ${s}[rfq] | ${s}[vendor] | ${s}[email] | ${s}[status]
    END
    Should Be True    ${count} > 0    No draft UC1 RFQs found to send

    # Give Mailpit a moment, then verify every email arrived with its PDF
    Sleep    2s
    Log To Console    \nChecking Mailpit...
    FOR    ${s}    IN    @{sent}
        IF    '${s}[status]' in ['SENT', 'ALREADY SENT']
            ${subject}=    Check Rfq Email Received    ${s}[rfq]    ${s}[email]
            Log To Console    OK: ${subject}
        END
    END