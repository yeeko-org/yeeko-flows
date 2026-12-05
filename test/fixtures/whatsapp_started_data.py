from test.fixtures.fake_contact import (
    FAKE_PHONE, FAKE_PROFILE_NAME, FAKE_WAMID
)

started_data = {
    "entry": [
        {
            "id": "112795704944207",
            "changes": [
                {
                    "field": "messages",
                    "value": {
                        "contacts": [
                            {
                                "wa_id": FAKE_PHONE,
                                "profile": {
                                    "name": FAKE_PROFILE_NAME
                                }
                            }
                        ],
                        "messages": [
                            {
                                "id": FAKE_WAMID,
                                "from": FAKE_PHONE,
                                        "text": {
                                            "body": "started"
                                        },
                                "type": "text",
                                        "timestamp": "1702960757"
                            }
                        ],
                        "metadata": {
                            "phone_number_id": "103571329211620",
                            "display_phone_number": "15550578839"
                        },
                        "messaging_product": "whatsapp"
                    }
                }
            ]
        }
    ],
    "object": "whatsapp_business_account"
}
