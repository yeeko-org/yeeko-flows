# This repo is public: test payloads take the sender from here, never
# a real person's number or name.

# WhatsApp reports Mexican mobiles with the extra 1 after the country
# code in `wa_id` / `from`; outgoing `to` uses the shape without it.
FAKE_PHONE = "5215500000000"
FAKE_PHONE_NO_1 = "525500000000"
FAKE_PROFILE_NAME = "Persona de Prueba"

# A real wamid is base64 of a small binary record that embeds the
# sender's number (bytes 3-15 here); this one embeds FAKE_PHONE.
FAKE_WAMID = (
    "wamid.HBgNNTIxNTUwMDAwMDAwMBUCABIYFjNFQjAxOEUxRDczOTRERkExMDIzODkA"
)
