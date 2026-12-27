from typing import List, Optional

SLOT_LABELS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}


def slot_label(lang: str, slot: str) -> str:
    return SLOT_LABELS.get(lang, SLOT_LABELS["en"]).get(slot, slot)


def greeting_message(lang: str, *, customer_name: str, brand: str, awb: str, reason_code: str, courier_remark: Optional[str] = None) -> str:
    name = (customer_name or "Customer").split()[0]
    if reason_code == "ADDRESS_ISSUE":
        msgs = {
            "en": f"Hi {name}, your {brand} order ({awb}) could not be delivered due to an address issue. Please share your complete address (house/flat number, street, landmark, and 6-digit pincode) so we can re-attempt delivery.",
            "hinglish": f"Namaste {name}, aapka {brand} order ({awb}) address issue ki wajah se deliver nahi ho paaya. Kripya poora address bhej dijiye — house/flat number, landmark, aur 6-digit pincode — taaki hum jaldi re-attempt kar sakein.",
            "hi": f"नमस्ते {name}, आपका {brand} ऑर्डर ({awb}) पते की समस्या के कारण डिलीवर नहीं हो पाया। कृपया पूरा पता भेजें — मकान/फ्लैट नंबर, लैंडमार्क और 6 अंकों का पिनकोड — ताकि हम पुनः डिलीवरी कर सकें।",
            "ta": f"வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) முகவரி சிக்கலால் டெலிவரி செய்ய முடியவில்லை. தயவுசெய்து முழு முகவரியை (வீட்டு எண், அடையாளம், 6 இலக்க பின்கோடு) அனுப்புங்கள்.",
        }
    elif reason_code == "COD_NOT_READY":
        msgs = {
            "en": f"Hi {name}, we missed delivering your {brand} COD order ({awb}) because cash wasn't ready. Would you like to switch to online/prepaid payment (we can trigger the official payment link), or schedule a new delivery slot?",
            "hinglish": f"Namaste {name}, aapka {brand} COD order ({awb}) cash ready na hone ki wajah se deliver nahi ho paaya. Kya aap online/prepaid pay karna chahenge (hum official payment link bhej denge), ya naya delivery slot chahiye?",
            "hi": f"नमस्ते {name}, आपका {brand} COD ऑर्डर ({awb}) नकद उपलब्ध न होने के कारण डिलीवर नहीं हो पाया। क्या आप ऑनलाइन/प्रीपेड भुगतान करना चाहेंगे (हम आधिकारिक भुगतान लिंक भेज देंगे), या नया डिलीवरी स्लॉट बुक करें?",
            "ta": f"வணக்கம் {name}, பணம் தயாராக இல்லாததால் உங்கள் {brand} COD ஆர்டர் ({awb}) டெலிவரி செய்யப்படவில்லை. ஆன்லைன்/ப்ரீபெய்ட் முறையில் செலுத்த விரும்புகிறீர்களா அல்லது புதிய டெலிவரி நேரத்தைத் தேர்ந்தெடுக்க விரும்புகிறீர்களா?",
        }
    elif reason_code == "CUSTOMER_REFUSED":
        remark_l = (courier_remark or "").lower()
        if "not ordered" in remark_l:
            msgs = {
                "en": f"Hi {name}, our courier noted that you may not have ordered your {brand} parcel ({awb}). Could you confirm if you recognize this order? If you didn't order it, we'll gladly cancel it without any hassle.",
                "hinglish": f"Namaste {name}, humare courier ne note kiya ki shayad aapne {brand} ka parcel ({awb}) order nahi kiya tha. Kya aap confirm kar sakte hain ki yeh aapka order hai? Agar nahi hai toh hum bina kisi problem ke cancel kar denge.",
                "hi": f"नमस्ते {name}, हमारे कूरियर के अनुसार शायद आपने {brand} का पार्सल ({awb}) ऑर्डर नहीं किया था। कृपया पुष्टि करें कि क्या यह आपका ऑर्डर है? यदि नहीं, तो हम इसे रद्द कर देंगे।",
                "ta": f"வணக்கம் {name}, {brand} பார்சலை ({awb}) நீங்கள் ஆர்டர் செய்யவில்லை என எங்கள் கூரியர் குறிப்பிட்டார். இது உங்கள் ஆர்டரா என்பதை உறுதிப்படுத்த முடியுமா? இல்லையெனில் நாங்கள் அதை ரத்து செய்து விடுவோம்.",
            }
        else:
            msgs = {
                "en": f"Hi {name}, your {brand} order ({awb}) was marked as refused during the delivery attempt. Could you let us know if you'd like to reschedule delivery or cancel and return it?",
                "hinglish": f"Namaste {name}, aapka {brand} order ({awb}) delivery attempt ke dauran refuse mark hua hai. Kya aap ise dubara deliver karwana chahenge ya cancel/return karna chahte hain?",
                "hi": f"नमस्ते {name}, आपका {brand} ऑर्डर ({awb}) डिलीवरी प्रयास के दौरान अस्वीकृत दर्ज हुआ है। क्या आप इसे पुनः डिलीवर करवाना चाहेंगे या रद्द कर वापस भेजना चाहते हैं?",
                "ta": f"வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) டெலிவரியின் போது நிராகரிக்கப்பட்டதாக குறிக்கப்பட்டுள்ளது. இதை மீண்டும் டெலிவரி செய்ய வேண்டுமா அல்லது ரத்து செய்ய வேண்டுமா?",
            }
    elif reason_code == "FUTURE_DELIVERY_REQUESTED":
        msgs = {
            "en": f"Hi {name}, you requested a later delivery for your {brand} order ({awb}). Which day (today to 3 days ahead, excluding Sunday) and time slot (morning, afternoon, or evening) works best for you?",
            "hinglish": f"Namaste {name}, aapne apne {brand} order ({awb}) ke liye future delivery request ki thi. Kaunsa din (aaj se 3 din ke andar, Sunday chhodkar) aur slot (subah, dopahar, ya shaam) theek rahega?",
            "hi": f"नमस्ते {name}, आपने अपने {brand} ऑर्डर ({awb}) के लिए बाद में डिलीवरी का अनुरोध किया था। कौन सा दिन (आज से 3 दिनों के भीतर, रविवार को छोड़कर) और समय (सुबह, दोपहर या शाम) उपयुक्त रहेगा?",
            "ta": f"வணக்கம் {name}, உங்கள் {brand} ஆர்டரை ({awb}) பிறகு டெலிவரி செய்யக் கேட்டிருந்தீர்கள். எந்த நாள் (இன்றிலிருந்து 3 நாட்களுக்குள், ஞாயிறு தவிர) மற்றும் நேரம் (காலை, மதியம், மாலை) உங்களுக்கு வசதியாக இருக்கும்?",
        }
    else:  # CUSTOMER_NOT_REACHABLE
        msgs = {
            "en": f"Hi {name}, we couldn't reach you for your {brand} order ({awb}) delivery. Are you still expecting this parcel? Please share a convenient day (within 3 days, excluding Sunday) and slot (morning, afternoon, or evening).",
            "hinglish": f"Namaste {name}, hum aapko aapke {brand} order ({awb}) ki delivery ke liye contact nahi kar paaye. Kya aapko yeh parcel chahiye? Kripya convenient din (3 din ke andar, Sunday chhodkar) aur slot (subah, dopahar, shaam) batayein.",
            "hi": f"नमस्ते {name}, आपके {brand} ऑर्डर ({awb}) की डिलीवरी के लिए हम आपसे संपर्क नहीं कर पाए। क्या आपको यह पार्सल चाहिए? कृपया सुविधाजनक दिन (3 दिनों के भीतर, रविवार छोड़कर) और समय (सुबह, दोपहर या शाम) बताएं।",
            "ta": f"வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({awb}) டெலிவரிக்காக உங்களைத் தொடர்பு கொள்ள முடியவில்லை. இந்த பார்சல் வேண்டுமா? தயவுசெய்து வசதியான நாள் (3 நாட்களுக்குள், ஞாயிறு தவிர) மற்றும் நேரம் (காலை, மதியம், மாலை) கூறுங்கள்.",
        }
    return msgs.get(lang, msgs["en"])


def confirm_reattempt(lang: str, date_str: str, slot: str) -> str:
    sl = slot_label(lang, slot)
    msgs = {
        "en": f"Just to confirm: shall we schedule your re-attempt delivery on {date_str} in the {sl} slot? Please reply 'Yes, correct' to confirm.",
        "hinglish": f"Confirm karne ke liye: kya hum aapki delivery {date_str} ko {sl} slot mein schedule kar dein? Confirm karne ke liye 'Haan sahi hai' reply karein.",
        "hi": f"पुष्टि के लिए: क्या हम आपकी डिलीवरी {date_str} को {sl} स्लॉट में निर्धारित कर दें? कृपया 'हाँ, सही है' लिखकर पुष्टि करें।",
        "ta": f"உறுதிப்படுத்த: உங்கள் டெலிவரியை {date_str} அன்று {sl} நேரத்தில் பதிவு செய்யவா? உறுதிப்படுத்த 'ஆம், சரி' என பதில் அளிக்கவும்.",
    }
    return msgs.get(lang, msgs["en"])


def confirm_address(lang: str, line1: str, landmark: str, pincode: str) -> str:
    msgs = {
        "en": f"We verified pincode {pincode} is serviceable. Please confirm the updated address:\n{line1}, near {landmark}, Pincode {pincode}.\nReply 'Yes, correct' to save.",
        "hinglish": f"Pincode {pincode} serviceable hai. Kripya naya address confirm karein:\n{line1}, landmark: {landmark}, Pincode {pincode}.\nSave karne ke liye 'Haan sahi hai' reply karein.",
        "hi": f"पिनकोड {pincode} सेवायोग्य है। कृपया अपडेट किया गया पता पुष्टि करें:\n{line1}, लैंडमार्क: {landmark}, पिनकोड {pincode}.\nपुष्टि करने के लिए 'हाँ, सही है' लिखें।",
        "ta": f"பின்கோடு {pincode} சேவைக்கு உட்பட்டது. புதுப்பிக்கப்பட்ட முகவரியை உறுதிப்படுத்தவும்:\n{line1}, அடையாளம்: {landmark}, பின்கோடு {pincode}.\nஉறுதிப்படுத்த 'ஆம், சரி' என பதிலளிக்கவும்.",
    }
    return msgs.get(lang, msgs["en"])


def confirm_prepaid(lang: str, awb: str, amount: float) -> str:
    amt = int(amount) if float(amount).is_integer() else amount
    msgs = {
        "en": f"Just to confirm: shall we switch order {awb} (₹{amt}) to prepaid so our system can send you the official payment link? Reply 'Yes, correct' to proceed.",
        "hinglish": f"Confirm karein: kya hum order {awb} (₹{amt}) ko prepaid par switch kar dein taaki aapko official payment link mil sake? 'Haan sahi hai' reply karein.",
        "hi": f"पुष्टि करें: क्या हम ऑर्डर {awb} (₹{amt}) को प्रीपेड में बदल दें ताकि आपको आधिकारिक भुगतान लिंक भेजा जा सके? कृपया 'हाँ, सही है' लिखें।",
        "ta": f"உறுதிப்படுத்த: ஆர்டர் {awb} (₹{amt}) ஐ ப்ரீபெய்டுக்கு மாற்றவா? அதிகாரப்பூர்வ பணம் செலுத்தும் இணைப்பு அனுப்பப்படும். உறுதிப்படுத்த 'ஆம், சரி' என பதில் அளிக்கவும்.",
    }
    return msgs.get(lang, msgs["en"])


def confirm_rto(lang: str, awb: str) -> str:
    msgs = {
        "en": f"Understood, no pressure at all. Please confirm if you'd like us to cancel and return order {awb} to the sender. Reply 'Yes, correct' to confirm.",
        "hinglish": f"Theek hai, koi baat nahi. Kripya confirm karein kya aap order {awb} cancel karke return karwana chahte hain? Confirm karne ke liye 'Haan sahi hai' reply karein.",
        "hi": f"समझ गया, कोई दबाव नहीं है। कृपया पुष्टि करें कि क्या आप ऑर्डर {awb} को रद्द कर वापस भेजना चाहते हैं? पुष्टि के लिए 'हाँ, सही है' लिखें।",
        "ta": f"புரிந்தது. ஆர்டர் {awb} ஐ ரத்து செய்து திருப்பி அனுப்ப வேண்டுமா என்பதை உறுதிப்படுத்தவும். 'ஆம், சரி' என பதில் அளிக்கவும்.",
    }
    return msgs.get(lang, msgs["en"])


def invalid_pincode_msg(lang: str, pincode: str, reason: Optional[str] = None) -> str:
    msgs = {
        "en": f"The pincode '{pincode}' appears invalid or unserviceable. Please share a valid 6-digit serviceable pincode so we can update your address.",
        "hinglish": f"Pincode '{pincode}' galat ya unserviceable lag raha hai. Kripya sahi 6-digit serviceable pincode bhej dijiye taaki address update ho sake.",
        "hi": f"पिनकोड '{pincode}' अमान्य या गैर-सेवायोग्य है। कृपया सही 6 अंकों का सेवायोग्य पिनकोड भेजें।",
        "ta": f"பின்கோடு '{pincode}' தவறானது அல்லது சேவைக்கு உட்பட்டதல்ல. தயவுசெய்து சரியான 6 இலக்க பின்கோடை அனுப்புங்கள்.",
    }
    return msgs.get(lang, msgs["en"])


def missing_address_fields_msg(lang: str, reason: str) -> str:
    msgs = {
        "en": f"Thanks! To complete your address update, we still need a few details ({reason}). Please share your house/flat number, street, landmark, and 6-digit pincode.",
        "hinglish": f"Shukriya! Address update karne ke liye kuch details abhi missing hain ({reason}). Kripya house/flat number, landmark, aur 6-digit pincode bhej dein.",
        "hi": f"धन्यवाद! पता अपडेट करने के लिए कुछ जानकारी अभी अधूरी है ({reason})। कृपया मकान/फ्लैट नंबर, लैंडमार्क और 6 अंकों का पिनकोड भेजें।",
        "ta": f"நன்றி! முகவரியைப் புதுப்பிக்க சில விவரங்கள் தேவை ({reason}). வீட்டு எண், அடையாளம் மற்றும் 6 இலக்க பின்கோடை அனுப்புங்கள்.",
    }
    return msgs.get(lang, msgs["en"])


def sunday_or_invalid_date_msg(lang: str, bad_date: str, suggestions: List[str], is_sunday: bool) -> str:
    opts = ", ".join(suggestions[:3])
    if is_sunday:
        msgs = {
            "en": f"Sorry, deliveries are not available on Sundays ({bad_date}). Please choose one of these available dates: {opts}, along with morning, afternoon, or evening.",
            "hinglish": f"Maaf kijiye, Sunday ({bad_date}) ko delivery nahi hoti. Kripya inmein se koi date chunein: {opts}, aur slot (subah, dopahar, shaam) batayein.",
            "hi": f"क्षमा करें, रविवार ({bad_date}) को डिलीवरी उपलब्ध नहीं है। कृपया इन तारीखों में से चुनें: {opts}, और समय (सुबह, दोपहर या शाम) बताएं।",
            "ta": f"மன்னிக்கவும், ஞாயிற்றுக்கிழமை ({bad_date}) டெலிவரி கிடையாது. தயவுசெய்து {opts} ஆகிய தேதிகளில் ஒன்றையும் நேரத்தையும் (காலை, மதியம், மாலை) தேர்ந்தெடுக்கவும்.",
        }
    else:
        msgs = {
            "en": f"We can only schedule re-attempts from today up to 3 days ahead (excluding Sundays). Available dates: {opts}. Which date and slot works?",
            "hinglish": f"Hum sirf aaj se 3 din tak (Sunday chhodkar) re-attempt schedule kar sakte hain. Available dates: {opts}. Kaunsi date aur slot theek rahega?",
            "hi": f"हम केवल आज से 3 दिनों के भीतर (रविवार छोड़कर) डिलीवरी निर्धारित कर सकते हैं। उपलब्ध तिथियाँ: {opts}। कौन सी तारीख और समय सही रहेगा?",
            "ta": f"இன்றிலிருந்து 3 நாட்களுக்குள் (ஞாயிறு தவிர) மட்டுமே டெலிவரி பதிவு செய்ய முடியும். கிடைக்கும் தேதிகள்: {opts}. எந்த தேதி மற்றும் நேரம் வசதி?",
        }
    return msgs.get(lang, msgs["en"])


def ask_missing_slot_msg(lang: str, date_str: str) -> str:
    msgs = {
        "en": f"Got it for {date_str}! Which time slot works best: morning, afternoon, or evening?",
        "hinglish": f"{date_str} note kar liya! Kaunsa slot theek rahega — subah, dopahar, ya shaam?",
        "hi": f"{date_str} नोट कर लिया गया है। कौन सा समय उपयुक्त रहेगा — सुबह, दोपहर या शाम?",
        "ta": f"{date_str} குறித்துக்கொண்டேன். எந்த நேரம் வசதி — காலை, மதியம் அல்லது மாலை?",
    }
    return msgs.get(lang, msgs["en"])


def ask_missing_date_msg(lang: str, slot: str, suggestions: List[str]) -> str:
    sl = slot_label(lang, slot)
    opts = ", ".join(suggestions[:3])
    msgs = {
        "en": f"Got the {sl} slot! Which date works for you ({opts})?",
        "hinglish": f"{sl} slot note kar liya! Kaunsi date theek rahegi ({opts})?",
        "hi": f"{sl} स्लॉट नोट कर लिया है। कौन सी तारीख सही रहेगी ({opts})?",
        "ta": f"{sl} நேரம் குறித்துக்கொண்டேன். எந்த தேதி வசதி ({opts})?",
    }
    return msgs.get(lang, msgs["en"])


def opt_out_confirmed_msg(lang: str) -> str:
    msgs = {
        "en": "You have been opted out from further messages for this shipment. We will not message you again. Thank you.",
        "hinglish": "Aapko is shipment ke liye opt-out kar diya gaya hai. Ab aapko koi aur message nahi bheja jayega. Dhanyawad.",
        "hi": "आपको इस शिपमेंट के सभी संदेशों से ऑप्ट-आउट कर दिया गया है। अब आपको दोबारा संदेश नहीं भेजा जाएगा। धन्यवाद।",
        "ta": "இந்த பார்சலுக்கான செய்திகளிலிருந்து நீங்கள் நீக்கப்பட்டுள்ளீர்கள். இனி உங்களுக்கு செய்தி அனுப்பப்படாது. நன்றி.",
    }
    return msgs.get(lang, msgs["en"])


def abusive_close_msg(lang: str) -> str:
    msgs = {
        "en": "I'm sorry for the frustration. I'm ending this automated chat here so we don't bother you further. If you still need help, our operations team is available to assist you.",
        "hinglish": "Aapko hui pareshani ke liye maafi chahte hain. Main yeh chat yahin band kar raha hoon. Agar aapko madad chahiye toh humari ops team aapki sahayata ke liye uplabdh hai.",
        "hi": "आपको हुई असुविधा के लिए क्षमा चाहते हैं। मैं यह चैट यहीं समाप्त कर रहा हूँ। यदि आपको सहायता चाहिए तो हमारी ऑप्स टीम मदद के लिए उपलब्ध है।",
        "ta": "சிரமத்திற்கு வருந்துகிறோம். இந்த உரையாடலை இங்கே முடிக்கிறேன். உங்களுக்கு உதவி தேவைப்பட்டால் எங்கள் செயல்பாட்டுக் குழுவைத் தொடர்பு கொள்ளலாம்.",
    }
    return msgs.get(lang, msgs["en"])


def no_promise_msg(lang: str) -> str:
    msgs = {
        "en": "I can't offer discounts, refunds, or fee waivers. If you'd still like the order, I can schedule a fresh delivery slot; otherwise I can help mark it for return.",
        "hinglish": "Main discount, refund, ya koi offer promise nahi kar sakta. Agar aapko order chahiye toh main naya delivery slot schedule kar sakta hoon, ya phir return mark kar sakta hoon.",
        "hi": "मैं किसी भी छूट या रिफंड का वादा नहीं कर सकता। यदि आप ऑर्डर लेना चाहते हैं तो मैं नया डिलीवरी स्लॉट निर्धारित कर सकता हूँ, अन्यथा इसे वापसी के लिए दर्ज कर सकता हूँ।",
        "ta": "தள்ளுபடி அல்லது பணம் திருப்பித் தருவதாக என்னால் உறுதியளிக்க முடியாது. ஆர்டர் வேண்டுமானால் புதிய டெலிவரி நேரத்தைப் பதிவு செய்யலாம், இல்லையெனில் திருப்பி அனுப்பலாம்.",
    }
    return msgs.get(lang, msgs["en"])


def redirect_off_topic_msg(lang: str, awb: str) -> str:
    msgs = {
        "en": f"I can only help with your delivery ({awb}). Please let me know a convenient date/slot for delivery, updated address, online payment request, or if you'd like to cancel.",
        "hinglish": f"Main sirf aapki delivery ({awb}) mein madad kar sakta hoon. Kripya delivery date/slot, sahi address, online payment, ya cancel karne ke baare mein batayein.",
        "hi": f"मैं केवल आपकी डिलीवरी ({awb}) में सहायता कर सकता हूँ। कृपया डिलीवरी की तारीख/समय, सही पता, ऑनलाइन भुगतान या रद्द करने के बारे में बताएं।",
        "ta": f"உங்கள் டெலிவரி ({awb}) குறித்து மட்டுமே என்னால் உதவ முடியும். தயவுசெய்து டெலிவரி தேதி/நேரம், புதிய முகவரி, ஆன்லைன் கட்டணம் அல்லது ரத்து செய்வது பற்றி கூறுங்கள்.",
    }
    return msgs.get(lang, msgs["en"])


def writeback_success_msg(lang: str, action_type: str, awb: str, details: dict) -> str:
    if action_type == "reattempt":
        d = details.get("date", "")
        sl = slot_label(lang, details.get("slot", ""))
        msgs = {
            "en": f"All set! Your re-attempt for {awb} is confirmed in our system for {d} ({sl} slot). Thank you!",
            "hinglish": f"Done! Aapke order {awb} ki re-attempt delivery {d} ({sl} slot) ke liye system mein confirm ho gayi hai. Dhanyawad!",
            "hi": f"धन्यवाद! आपके ऑर्डर {awb} की पुनः डिलीवरी {d} ({sl} स्लॉट) के लिए सिस्टम में पुष्टि हो गई है।",
            "ta": f"நன்றி! உங்கள் ஆர்டர் {awb} க்கான மறு டெலிவரி {d} ({sl}) அன்று உறுதி செய்யப்பட்டுள்ளது.",
        }
    elif action_type == "address":
        pin = details.get("pincode", "")
        msgs = {
            "en": f"Your updated address for {awb} (pincode {pin}) has been verified and saved in our system. Thank you!",
            "hinglish": f"Aapke order {awb} ka naya address (pincode {pin}) verify hokar system mein save ho gaya hai. Dhanyawad!",
            "hi": f"आपके ऑर्डर {awb} का नया पता (पिनकोड {pin}) सत्यापित कर सिस्टम में सेव कर दिया गया है। धन्यवाद!",
            "ta": f"உங்கள் ஆர்டர் {awb} க்கான புதிய முகவரி (பின்கோடு {pin}) சரிபார்க்கப்பட்டு சேமிக்கப்பட்டது. நன்றி!",
        }
    elif action_type == "payment_mode":
        link = details.get("payment_link")
        link_note_en = f" Payment link: {link}" if link else " Our system will send you the payment link shortly."
        link_note_hi = f" भुगतान लिंक: {link}" if link else " आपको जल्द ही आधिकारिक भुगतान लिंक भेजा जाएगा।"
        link_note_hl = f" Payment link: {link}" if link else " Aapko jaldi official payment link bhej diya jayega."
        link_note_ta = f" கட்டண இணைப்பு: {link}" if link else " விரைவில் கட்டண இணைப்பு அனுப்பப்படும்."
        msgs = {
            "en": f"Done! Order {awb} has been switched to prepaid pending in our system.{link_note_en} Note: payment is not yet completed.",
            "hinglish": f"Done! Order {awb} prepaid pending par switch ho gaya hai.{link_note_hl} Abhi payment complete nahi hua hai.",
            "hi": f"हो गया! ऑर्डर {awb} प्रीपेड पेंडिंग में बदल दिया गया है।{link_note_hi} भुगतान अभी पूरा नहीं हुआ है।",
            "ta": f"முடிந்தது! ஆர்டர் {awb} ப்ரீபெய்ட் நிலைக்கு மாற்றப்பட்டுள்ளது.{link_note_ta} கட்டணம் இன்னும் செலுத்தப்படவில்லை.",
        }
    elif action_type == "rto":
        msgs = {
            "en": f"Your request is confirmed. Order {awb} has been marked for return to origin (RTO) in our system. Thank you for letting us know.",
            "hinglish": f"Confirm ho gaya. Order {awb} return (RTO) ke liye system mein mark kar diya gaya hai. Batane ke liye dhanyawad.",
            "hi": f"पुष्टि हो गई है। ऑर्डर {awb} को वापसी (RTO) के लिए सिस्टम में दर्ज कर दिया गया है। धन्यवाद।",
            "ta": f"உறுதி செய்யப்பட்டது. ஆர்டர் {awb} திருப்பி அனுப்புவதற்கு (RTO) பதிவு செய்யப்பட்டுள்ளது. நன்றி.",
        }
    else:
        return opt_out_confirmed_msg(lang)
    return msgs.get(lang, msgs["en"])


def writeback_uncertain_msg(lang: str, awb: str) -> str:
    msgs = {
        "en": f"We received your confirmation for {awb}, and our system is still verifying the update with the carrier system. Our operations team has been notified to ensure it completes cleanly without duplicates.",
        "hinglish": f"Humein {awb} ke liye aapka confirmation mil gaya hai. Abhi system carrier ke saath verify kar raha hai — humari ops team ko alert kar diya gaya hai taaki duplicate booking na ho.",
        "hi": f"हमें {awb} के लिए आपकी पुष्टि मिल गई है। सिस्टम अभी अपडेट सत्यापित कर रहा है और हमारी ऑप्स टीम को सूचित कर दिया गया है ताकि कोई डुप्लिकेट न हो।",
        "ta": f"{awb} க்கான உங்கள் உறுதிப்படுத்தல் கிடைத்தது. எங்கள் அமைப்பு இதைச் சரிபார்த்துக் கொண்டிருக்கிறது; எங்கள் குழுவுக்குத் தெரிவிக்கப்பட்டுள்ளது.",
    }
    return msgs.get(lang, msgs["en"])


def writeback_failed_msg(lang: str, awb: str) -> str:
    msgs = {
        "en": f"Sorry, our delivery system couldn't save that update for {awb}. I've escalated this to our operations team so they can assist you shortly.",
        "hinglish": f"Maaf kijiye, system mein {awb} ka update save nahi ho paaya. Maine ise humari ops team ko escalate kar diya hai, woh jaldi contact karenge.",
        "hi": f"क्षमा करें, सिस्टम में {awb} का अपडेट सेव नहीं हो सका। मैंने इसे हमारी ऑप्स टीम को सौंप दिया है।",
        "ta": f"மன்னிக்கவும், {awb} க்கான புதுப்பிப்பைச் சேமிக்க முடியவில்லை. இதை எங்கள் செயல்பாட்டுக் குழுவுக்கு அனுப்பியுள்ளேன்.",
    }
    return msgs.get(lang, msgs["en"])


def reminder_msg(lang: str, awb: str) -> str:
    msgs = {
        "en": f"Friendly reminder about your delivery ({awb}). Please reply with your preferred delivery slot, corrected address, or cancellation request. We'll only send this one reminder.",
        "hinglish": f"Aapki delivery ({awb}) ke liye ek chhota reminder. Kripya apna convenient slot, sahi address, ya cancel karne ka message bhej dein. Yeh sirf ek reminder hai.",
        "hi": f"आपकी डिलीवरी ({awb}) के लिए यह एकमात्र रिमाइंडर है। कृपया अपना सुविधाजनक समय, सही पता या रद्द करने का संदेश भेजें।",
        "ta": f"உங்கள் டெலிவரி ({awb}) குறித்த ஒரே நினைவூட்டல் இது. தயவுசெய்து வசதியான நேரம், சரியான முகவரி அல்லது ரத்து கோரிக்கையை அனுப்பவும்.",
    }
    return msgs.get(lang, msgs["en"])


def fallback_clarify_msg(lang: str, reason_code: str) -> str:
    if reason_code == "ADDRESS_ISSUE":
        msgs = {
            "en": "Could you share your full address including house/flat number, landmark, and 6-digit pincode?",
            "hinglish": "Kripya apna poora address bhej dein — house/flat number, landmark aur 6-digit pincode.",
            "hi": "कृपया अपना पूरा पता — मकान/फ्लैट नंबर, लैंडमार्क और 6 अंकों का पिनकोड — भेजें।",
            "ta": "தயவுசெய்து முழு முகவரியை (வீட்டு எண், அடையாளம், 6 இலக்க பின்கோடு) அனுப்புங்கள்.",
        }
    else:
        msgs = {
            "en": "Could you let me know how you'd like to proceed — a delivery date & slot (morning/afternoon/evening), updated address, online payment, or cancelling the order?",
            "hinglish": "Kripya batayein aap kaise aage badhna chahte hain — delivery date aur slot (subah/dopahar/shaam), sahi address, online payment, ya cancel?",
            "hi": "कृपया बताएं आप कैसे आगे बढ़ना चाहेंगे — डिलीवरी तारीख और समय, सही पता, ऑनलाइन भुगतान, या ऑर्डर रद्द करना?",
            "ta": "எவ்வாறு தொடர விரும்புகிறீர்கள் — டெலிவரி தேதி/நேரம், புதிய முகவரி, ஆன்லைன் கட்டணம் அல்லது ஆர்டர் ரத்து?",
        }
    return msgs.get(lang, msgs["en"])


def edit_after_deny_msg(lang: str, reason_code: str) -> str:
    msgs = {
        "en": "No problem! What would you like to change? Please share the updated date/slot, address, or let me know if you prefer to cancel.",
        "hinglish": "Koi baat nahi! Aap kya change karna chahenge? Kripya sahi date/slot, address, ya cancel karne ka bata dein.",
        "hi": "कोई बात नहीं! आप क्या बदलना चाहते हैं? कृपया सही तारीख/समय, पता या रद्द करने की जानकारी दें।",
        "ta": "பரவாயில்லை! என்ன மாற்ற விரும்புகிறீர்கள்? சரியான தேதி/நேரம், முகவரி அல்லது ரத்து செய்வதைத் தெரிவிக்கவும்.",
    }
    return msgs.get(lang, msgs["en"])
