# WhatsApp Business setup

For the clinic phone (+91 72495 45606). Everything here is set up in the **WhatsApp Business** app: **Settings → Business tools**. It takes about 30 minutes.

The timings, links and emergency wording match the website. If clinic timings change, update the website (`site.json`), the greeting message and the `/timings` quick reply together.

**Never in WhatsApp messages or labels:** fees in automatic messages, promises about results, or medical advice from staff. Treatment questions go to the doctor.

---

## 1. Business profile

**Business tools → Business profile**

| Field | What to enter |
|---|---|
| Name | Dr Sajal Kamat's Diabetes, Thyroid and Hormone Care (same as Google) |
| Category | Medical & health |
| Description | Consultant Endocrinologist in Pune. Diabetes, thyroid, PMOS (PCOS), weight, bone and hormone care for adults, children and teenagers. Clinic at Morewadi, Pimpri; consultations at Sahyadri Hospital, Deccan Gymkhana. Online consultations on Thursdays. Not for emergencies: call 112. |
| Address | First Floor, Shop B-111, Gera's Imperium Oasis, Morewadi, Pimpri Colony, Pune 411018 |
| Business hours | Mon, Tue, Wed, Fri 5:30 pm – 7 pm · Thu 5 pm – 7 pm · Sat 4:30 pm – 7 pm · Sun closed |
| Website | https://drsajalkamat.com |
| Email | Leave blank (none published yet) |
| Profile photo | [whatsapp-profile-photo.png](whatsapp-profile-photo.png): the logo emblem, 640 × 640, with a margin for the round crop. The business name already shows beside it, and the emblem matches the website icon. (Not the full logo: the circle cuts off its text. [whatsapp-profile-photo-name.png](whatsapp-profile-photo-name.png), with the name below, was considered and not chosen.) |

---

## 2. Greeting message

**Business tools → Greeting message → On.** Send to: **Everyone** (it goes to new chats, and to anyone who has not messaged for 14 days).

WhatsApp allows only one greeting, so it is in English first, then Marathi. The Marathi timings use the same wording as the Marathi Contact page.

```text
Hello 🙏 Thank you for contacting Dr Sajal Kamat's Diabetes, Thyroid and Hormone Care.

Pimpri clinic timings:
Mon–Wed and Fri: 5:30 pm – 7 pm
Sat: 4:30 pm – 7 pm
Thu: online consultations only
Sun: closed

Please send the patient's name and how we can help. Our team will reply to arrange a time.

First visit: https://drsajalkamat.com/resources/first-visit/

नमस्कार 🙏 कृपया रुग्णाचे नाव व कशासाठी भेट हवी ते पाठवा. आमची टीम वेळ ठरवण्यासाठी उत्तर देईल.

पिंपरी क्लिनिकच्या वेळा:
सोम–बुध, शुक्र: संध्याकाळी 5:30 – 7:00
शनि: संध्याकाळी 4:30 – 7:00
गुरु: फक्त ऑनलाइन अपॉइंटमेंट
रवि: बंद

This number is not for emergencies. In an emergency call 112 or 108, or go to the nearest hospital. आपत्कालीन परिस्थितीत 112 किंवा 108 वर कॉल करा.
```

---

## 3. Away message (Sundays)

**Business tools → Away message → On.** Schedule: **Custom schedule**, Sunday 12:00 am to Monday 9:00 am. Send to: **Everyone**.

```text
Hello 🙏 The clinic is closed on Sundays. We will reply on Monday.

रविवारी क्लिनिक बंद असते. आम्ही सोमवारी उत्तर देऊ.

In an emergency, please do not wait for a reply: call 112 or 108, or go to the nearest hospital. आपत्कालीन परिस्थितीत 112 किंवा 108 वर कॉल करा.
```

For leave or holidays, edit the first line (for example "The clinic is closed from 24 to 27 December. We will reply on 28 December.") and set the schedule to those dates. Change it back afterwards.

---

## 4. Quick replies

**Business tools → Quick replies → +.** In a chat, type `/` and pick the reply. Staff can edit the text before sending.

### /timings
```text
Pimpri clinic timings:
Mon–Wed and Fri: 5:30 pm – 7 pm
Sat: 4:30 pm – 7 pm
Thu: online consultations only
Sun: closed

Please message or call before visiting, so we can give you a time.

पिंपरी क्लिनिकच्या वेळा:
सोम–बुध, शुक्र: संध्याकाळी 5:30 – 7:00
शनि: संध्याकाळी 4:30 – 7:00
गुरु: फक्त ऑनलाइन अपॉइंटमेंट
रवि: बंद
भेटीला येण्यापूर्वी कृपया WhatsApp वर संदेश पाठवा किंवा फोन करा.
```

### /pimpri
```text
Dr Sajal's Clinic, Pimpri
First Floor, Shop B-111, Gera's Imperium Oasis, Morewadi, Pimpri Colony, Pune 411018

Map: https://www.google.com/maps/search/?api=1&query=JRJ2%2BCR%20Pimpri%20Colony%2C%20Pune%2C%20Maharashtra%20411018
```

### /sahyadri
```text
Dr Sajal Kamat also sees patients at Sahyadri Super Speciality Hospital, Deccan Gymkhana (Plot No. 30-C, Karve Road, Pune 411004).

For appointments there, please call the hospital reception on +91 20 4713 8766.

Map: https://www.google.com/maps/search/?api=1&query=Sahyadri%20Super%20Speciality%20Hospital%2C%20Plot%20No.%2030-C%2C%20Karve%20Road%2C%20Deccan%20Gymkhana%2C%20Pune%20411004
```

### /firstvisit
```text
For your first visit, please bring:
• All previous reports, prescriptions and discharge summaries
• Your current medicines (or the strips), including supplements
• Home sugar or blood pressure readings, or your sensor app
• For children: height and weight records, and both parents' heights

More details: https://drsajalkamat.com/resources/first-visit/
```

### /online
```text
Online consultations are on Thursdays by WhatsApp video call, for new and follow-up patients, in India or abroad.

To book, please send:
• Patient's name and age
• City (and country, if outside India)
• Email address (the prescription is sent by email)

Then:
1. Send recent reports here before the appointment.
2. Pay by UPI before the call. We will share the details with your time.
3. Join the video call at the agreed time on Thursday.

Details: https://drsajalkamat.com/online-consultation/
```

### /fasting
```text
If a test needs fasting: no food for 8 to 10 hours before the test. Water is allowed.

If you take insulin or sugar-lowering tablets, please ask us before fasting, as skipping meals on these medicines can cause low sugar.
```

### /emergency
```text
This WhatsApp number is not monitored for emergencies. Please call 112 or 108 (ambulance), or go to the nearest hospital emergency department now.
```

### /review
Already written: see [whatsapp-review-request.md](whatsapp-review-request.md).

---

## 5. Labels

**Business tools → Labels.** Labels are for the front desk's workflow only. **Never use a diagnosis or health detail as a label** (for example "Diabetes" or "PMOS"): labels are patient data stored on the phone.

| Label | Use |
|---|---|
| New patient | First enquiry, not yet booked |
| Appointment booked | Time given; remove after the visit |
| Online – Thursday | Online consultation booked |
| UPI pending | Online consultation: payment not yet received |
| Reports received | Reports sent before an online consultation |
| Doctor to reply | A question that needs the doctor; staff do not answer it |
| Review sent | The `/review` message has been sent (send once only) |

Remove "Appointment booked", "UPI pending" and "Reports received" after the visit.

---

## 6. Phone and privacy

- Turn on a screen lock on the clinic phone, and two-step verification in WhatsApp (**Settings → Account → Two-step verification**).
- Reports sent on WhatsApp are saved to the phone's gallery by default. Turn off **Settings → Chats → Media visibility** so they stay out of the gallery.
- Delete forwarded reports from the phone once they are in the patient's file.
