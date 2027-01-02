import { useI18n } from '../i18n/LanguageContext.jsx'

const CONTACT_URL = 'https://damian-kowalczyk.dev'

// long-form copy lives here, not in translations.js: it is used only on this page
const COPY = {
  en: {
    title: 'Privacy policy',
    intro:
      'CinemaApp is a non-commercial portfolio project. It is not a real cinema: tickets are not valid anywhere and payments run in Stripe test mode, so no money is charged.',
    sections: [
      {
        title: 'What data is stored',
        items: [
          'When you sign in: your account identifier and e-mail address, and with Google sign-in also the basic profile data (name, picture) Google passes to Auth0. We never see your Google password.',
          'When you book: the chosen screening and seats, your account identifier or, for guests, the e-mail address and name you enter.',
          'When you use the AI assistant: the messages you send. The conversation history kept by the app expires after an hour.',
        ],
      },
      {
        title: 'What it is used for',
        items: [
          'Only to run the demo: signing you in, handling the booking and the test payment, and sending the ticket by e-mail. The data is not sold or used for advertising.',
        ],
      },
      {
        title: 'Services that process the data',
        items: [
          'Auth0 and Google (sign-in), Stripe (test payments), Brevo (ticket e-mails), OpenAI (AI assistant), YouTube (trailers, only after you press play).',
          'Posters and fonts are loaded from TMDB and Google Fonts, which receive your IP address.',
        ],
      },
      {
        title: 'Cookies and browser storage',
        items: [
          'One sign-in cookie, and the selected language saved in your browser. There are no advertising or analytics cookies.',
        ],
      },
      {
        title: 'Your data',
        items: [
          'You can ask for a copy of your data or for its deletion at any time. Please do not enter real card details or sensitive information in the demo.',
        ],
      },
    ],
    contact: 'Contact:',
    updated: 'Last updated: 2 January 2027',
  },
  pl: {
    title: 'Polityka prywatności',
    intro:
      'CinemaApp to niekomercyjny projekt do portfolio. To nie jest prawdziwe kino: bilety nigdzie nie są ważne, a płatności działają w trybie testowym Stripe, więc nie pobieramy żadnych pieniędzy.',
    sections: [
      {
        title: 'Jakie dane są zapisywane',
        items: [
          'Przy logowaniu: identyfikator konta i adres e-mail, a przy logowaniu przez Google także podstawowe dane profilu (imię i nazwisko, zdjęcie), które Google przekazuje do Auth0. Nigdy nie widzimy hasła do Google.',
          'Przy rezerwacji: wybrany seans i miejsca oraz identyfikator konta, a u gości podany adres e-mail i imię.',
          'Przy korzystaniu z asystenta AI: wysłane wiadomości. Historia rozmowy zapisana w aplikacji wygasa po godzinie.',
        ],
      },
      {
        title: 'Do czego służą',
        items: [
          'Tylko do działania dema: logowania, obsługi rezerwacji i testowej płatności oraz wysłania biletu e-mailem. Dane nie są sprzedawane ani używane do reklam.',
        ],
      },
      {
        title: 'Usługi, które przetwarzają dane',
        items: [
          'Auth0 i Google (logowanie), Stripe (testowe płatności), Brevo (maile z biletami), OpenAI (asystent AI), YouTube (zwiastuny, dopiero po włączeniu odtwarzania).',
          'Plakaty i czcionki są pobierane z TMDB i Google Fonts, które otrzymują adres IP.',
        ],
      },
      {
        title: 'Pliki cookie i pamięć przeglądarki',
        items: [
          'Jeden plik cookie do logowania oraz wybrany język zapisany w przeglądarce. Nie ma plików cookie reklamowych ani analitycznych.',
        ],
      },
      {
        title: 'Twoje dane',
        items: [
          'W każdej chwili możesz poprosić o kopię swoich danych albo o ich usunięcie. Nie podawaj w demie prawdziwych danych karty ani poufnych informacji.',
        ],
      },
    ],
    contact: 'Kontakt:',
    updated: 'Ostatnia aktualizacja: 2 stycznia 2027',
  },
}

function Privacy() {
  const { lang } = useI18n()
  const copy = COPY[lang] ?? COPY.en

  return (
    <article className="legal">
      <div className="page-header">
        <h1>{copy.title}</h1>
        <p>{copy.intro}</p>
      </div>
      {copy.sections.map((section) => (
        <section key={section.title}>
          <h3>{section.title}</h3>
          {section.items.map((item) => (
            <p key={item}>{item}</p>
          ))}
        </section>
      ))}
      <p>
        {copy.contact} <a href={CONTACT_URL}>damian-kowalczyk.dev</a>
      </p>
      <p>{copy.updated}</p>
    </article>
  )
}

export default Privacy
