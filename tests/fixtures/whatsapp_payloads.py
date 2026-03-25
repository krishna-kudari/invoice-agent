"""
Realistic WhatsApp Cloud API webhook payloads for testing.
"""

TEXT_MESSAGE = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "123456",
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "messages": [{
                    "from": "919876543210",
                    "id": "wamid.text1",
                    "type": "text",
                    "text": {"body": "invoice chahiye bhai"}
                }]
            },
            "field": "messages"
        }]
    }]
}

GSTIN_MESSAGE = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "123456",
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "messages": [{
                    "from": "919876543210",
                    "id": "wamid.text2",
                    "type": "text",
                    "text": {"body": "GSTIN: 29ABCDE1234F1Z5"}
                }]
            },
            "field": "messages"
        }]
    }]
}

AUDIO_MESSAGE = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "123456",
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "messages": [{
                    "from": "919876543210",
                    "id": "wamid.audio1",
                    "type": "audio",
                    "audio": {"id": "media_id_abc123", "mime_type": "audio/ogg; codecs=opus"}
                }]
            },
            "field": "messages"
        }]
    }]
}

IMAGE_MESSAGE = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "123456",
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "messages": [{
                    "from": "919876543210",
                    "id": "wamid.img1",
                    "type": "image",
                    "image": {"id": "media_id_img456", "mime_type": "image/jpeg"}
                }]
            },
            "field": "messages"
        }]
    }]
}
