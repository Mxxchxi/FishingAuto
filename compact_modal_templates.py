"""Compact FHD Take Item references, calibrated from two approved screenshots.
Patches contain only UI controls, the worm icon and slider endpoint.
No full screenshot, account identifiers or quantity digits are included.
Coordinates use the existing fixed half-FHD grid (960x540).
"""
import base64,zlib
import numpy as np

DATA={
"take":((19,57),"eNqVk6F6gzAQx18DEVEREVGBQCAqEAhERUREBKICgYiIQFQgJioQFYiJionJioqKiokKRAUCgUBEIBB9hD3ALoG2rJugfz74wuV+yV1yRwiZIWvQfTBBhCDwR9h2XQejF0gyg42wzxjnnAYvoBg4QsNYgCJO55NB2BDTUEgtIUKKdaoT5fOeA1JybyqlN4wNtbsAGDFsrP3jpMQyPlZvNBPm8LXRZkKkX0VRfheQJ7NhetVc2zN4LJUz5HzKs+MA9NvB0OFSJh+g3QaC5a5Zt5RBrc5cZbVo1AFZp73qskPb+Kruqu5gFgNQrBtQvdegYzKoJKtUJ7trtCsz5VnH/P3od3mRq/AzjysD6lCTsttmWSqkYHMTSiXz86ZL2rzM2ktBINRtKVUFLx9ACIuuINa8P9WQ9ikkvp0m6yAlksZvElkRc9IoSNPF2g3ZIgEXuEeHCQOBYuoMx3gv3v7nZrudMVwGfHymC0dzzBs5PRx//Q8WqFWEPBauoigKmTesh8aOf0AjYqqceEtGqTd/WvX3+Bkc9eMtoVFj/hvrAAL5SgffG1kLzx4VOVE/cH7nnQ=="),
"modal_bait":((31,26),"eNq1kqF2wzAMRX9h0EBAQEDAwEDAwMBAwMAgwCDAIKAgIGCgYLBgHz6lTZtk2zlDc1B8/Y6vZDn3TwvIE/yyzzlKkFTwGwRhAHD2hXACGNDo4zT5U2I9fweWZNqJR7inHsTxHvGQpvj8B7cbEtJCUdXshNFcXiF20pcu0bQRRh2A8ElGnmoU5lTHKTkc5RkaMnHrpXpJeRrVp2ETx6ZSs/hJYxtvJZYwbQrBX7KmICX2z6UGkZ42S/A09K4hJfb5vc7XtmlbbW9WaGmGew0fo0Z4lYZrg4GIA9GS407WTlkSyZtuzUnc3o61cWiRmJJqkUOzw0rYh5h1VuUDEXJoV7Q56VUVDyQSAPE4X25zq/n43oHtfo6tDsNQjgSMOGS7KFdNenxtz2j1rKRYOedRM2JyYnIFz1MFa0FetKafw2gOxLTO3F/rC6g7dtU="),
"max":((15,23),"eNqTkCANyEjIqCADBai4igEq0FFAiJogS8gAzdAxMPCoMPCpMIgpMUnIcahxMDBRgShOuJKw5IDBlgMeLgfWTAApB1oHJFMObNhzIGTLhAaDnjMeYGEJFaCpKTuWTNjTsWPFFo8DK0CqdYBmAymPEgOXihIPi4qMDIcGBwMDoNkyKO4zATlJB+QS7O4GehLJlxpAX8qAFMuASHhAyCBYMigBBAEAoMNFWQ=="),
"confirm":((15,39),"eNq9jy0TwyAMhv9wBHKiYmJiAlExMVFRgYhAVCAQFRMVFRMVCEREBQKBQFRUjn20VHZ3u713CW/Cc5Awtk8A8FX9C8G+R+HFZXZxqbfmBau8GyvvXUk9G1UyNAzekwi8cJg/HRUcSLNuoEk4HTUqa+QpttNdzTJjoWLgEBqiLgQVb1JbE4OpvfPjButJqo6k0yTUrMOZoTXY2qvH1mywAzaYQjCRiAsWjNeCH2WZ5qr5dtO8K7y7z/NztWL/1gOm7ybk"),
"maxed":((15,18),"eNpdj6ERwzAMRdcQEBAQEBA0zAAeIKCwMMCDFHiMgg5h0FEyQECBQUFAZSu+pn3Ep3ff/hYAACIgEULHDxQ1hGBAqvMtz6pDWeK+Gw/R4yZr3jtZ2cYQwjStblYVC6WUlqW6eYtY5mpcXm6qqj/MUtyUnmnlErcmtihHl5XFUuszCo9/I6s0GL4Q20ynvX52hD+QPy54UWk="),
}
MODAL_ROIS={"take":(375,202,446,233),"modal_bait":(390,245,430,288),"max":(544,242,581,269),"confirm":(504,311,557,338),"maxed":(553,278,585,305)}
def load_modal():
    return {k:np.frombuffer(zlib.decompress(base64.b64decode(v)),np.uint8).reshape(shape) for k,(shape,v) in DATA.items()}
