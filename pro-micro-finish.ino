#include <Wire.h>
#include <LiquidCrystal_I2C.h>
////////////////////
#include <HID-Project.h>
#include <HID-Settings.h>

unsigned long lastPotSend = 0;
const unsigned long POT_INTERVAL = 10; // ms (100 Hz)


const int btn1 = 16;
const int btn2 = 15;
const int btn3 = 6;
const int btn4 = 9;
const int btn5 = 8;
const int btn6 = 7;
////////////////////
LiquidCrystal_I2C lcd(0x27, 20, 4); // adresse I2C (0x27 ou 0x3F selon ton module)

String inputString = "";
bool stringComplete = false;

// --- Caractères personnalisés ---
byte degreeChar[8] = { // °
  0b00100,
  0b01010,
  0b00100,
  0b00000,
  0b00000,
  0b00000,
  0b00000,
  0b00000
};

byte arrow_up[8] = { // ↑
  0b00100,
  0b01110,
  0b10101,
  0b00100,
  0b00100,
  0b00100,
  0b00100,
  0b00000
};

byte arrow_down[8] = { // ↓
  0b00100,
  0b00100,
  0b00100,
  0b00100,
  0b10101,
  0b01110,
  0b00100,
  0b00000
};

byte space[8] = { // 
  0b00000,
  0b00000,
  0b00000,
  0b00000,
  0b00000,
  0b00000,
  0b00000,
  0b00000
};

// --- Stockage des 4 lignes actuelles pour comparaison et éviter le clignotement ---
String lcdLines[4] = {"", "", "", ""};

////////////veille/////////
unsigned long lastDataTime = 0;  // timestamp dernière réception
bool lcdOff = false;             // état de l'écran
const unsigned long SLEEP_TIMEOUT = 10000; // 10 secondes
///////////////////////////



void setup() {
  Serial.begin(115200);
  lcd.init();
  lcd.backlight();

  // Création des caractères personnalisés
  lcd.createChar(0, degreeChar); // °
  lcd.createChar(1, arrow_up);   // ↑
  lcd.createChar(2, arrow_down); // ↓
  lcd.createChar(3, space); //  

  lcd.setCursor(0, 0);
  lcd.print("Waiting data...");
  ////////////////////////////////
  pinMode(btn1, INPUT_PULLUP);
  pinMode(btn2, INPUT_PULLUP);
  pinMode(btn3, INPUT_PULLUP);
  pinMode(btn4, INPUT_PULLUP);
  pinMode(btn5, INPUT_PULLUP);
  pinMode(btn6, INPUT_PULLUP);
  Consumer.begin(); // pour les touches multimédia
  lcd.setCursor(0, 2);
  lcd.print("touches initialisees");
}

// --- Fonction pour écrire les caractères spéciaux correctement ---
void printSpecial(String s) {
  for (int i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '@') lcd.write(byte(0));   // °
    else if (c == '^') lcd.write(byte(1)); // ↑
    else if (c == 'v') lcd.write(byte(2)); // ↓
    else if (c == '$') lcd.write(byte(3)); // 
    else lcd.print(c);
  }
}


// --- Fonction pour sécuriser l'affichage ligne par ligne ---
void writeLine(int row, String s) {
  // Tronque ou complète la ligne à 20 caractères
  if (s.length() > 20) s = s.substring(0, 20);
  else while (s.length() < 20) s += " ";

  // N’écrit que si la ligne a changé
  if (s != lcdLines[row]) {
    lcd.setCursor(0, row);
    printSpecial(s);
    lcdLines[row] = s;
  }
}

// --- Affiche les stats sur le LCD ---
void displayStats(String data) {
  // Sépare les 4 lignes via '|'
  int p1 = data.indexOf('|');
  int p2 = data.indexOf('|', p1 + 1);
  int p3 = data.indexOf('|', p2 + 1);

  String l1 = data.substring(0, p1);
  String l2 = data.substring(p1 + 1, p2);
  String l3 = data.substring(p2 + 1, p3);
  String l4 = data.substring(p3 + 1);

  // Affichage ligne par ligne sans clear()
  writeLine(0, l1);
  writeLine(1, l2);
  writeLine(2, l3);
  writeLine(3, l4);
}


void loop() {
  if (millis() - lastPotSend >= POT_INTERVAL) {
  lastPotSend = millis();

  int p0 = analogRead(A3);
  int p1 = analogRead(A0);
  int p2 = analogRead(A1);

  Serial.print(p0);
  Serial.print(";");
  Serial.print(p1);
  Serial.print(";");
  Serial.println(p2);
  }

  // Lecture du port série
  while (Serial.available()) {
    char c = Serial.read();
    lastDataTime = millis();  // met à jour le temps de dernière donnée
    if (lcdOff) {
        lcd.backlight();      // rallume l'écran si il était éteint
        lcdOff = false;
    }
    if (c == '\n') {
        stringComplete = true;
    } else {
        inputString += c;
    }
  }
  // Une ligne complète reçue
  if (stringComplete) {
    if (inputString.startsWith("STATS:")) {
      inputString.remove(0, 6); // retire "STATS:"
      displayStats(inputString);
    }
    inputString = "";
    stringComplete = false;
  }
  ///////////////////// partie touches ///////////////////////////

  if (digitalRead(btn1) == LOW) {
    BootKeyboard.press(KEY_LEFT_CTRL);
    BootKeyboard.press(KEY_LEFT_SHIFT);
    BootKeyboard.press(KEY_LEFT_ALT);
    BootKeyboard.press('d');  // q = a en qwerty
    delay(50);
    BootKeyboard.releaseAll();
    while(digitalRead(btn1) == LOW) delay(10); // attendre relâchement
    delay(150);
  }

  if (digitalRead(btn3) == LOW) {
    BootKeyboard.press(KEY_LEFT_CTRL);
    BootKeyboard.press(KEY_LEFT_SHIFT);
    BootKeyboard.press(KEY_LEFT_ALT);
    BootKeyboard.press('q');  // q = a en qwerty
    delay(50);
    BootKeyboard.releaseAll();
    while(digitalRead(btn3) == LOW) delay(10); // attendre relâchement
    delay(150);
  }

  // Pause / Lecture
  if (digitalRead(btn4) == LOW) {
    Consumer.write(MEDIA_PLAY_PAUSE);
    while(digitalRead(btn4) == LOW) delay(10);
    delay(150);
  }
  
  if (digitalRead(btn5) == LOW) {
    Consumer.write(MEDIA_NEXT);
    while(digitalRead(btn5) == LOW) delay(10); // attendre relâchement
    delay(150);
  }
  
  if (digitalRead(btn6) == LOW) {
      BootKeyboard.press(KEY_LEFT_CTRL);
      BootKeyboard.press(KEY_LEFT_SHIFT);
      BootKeyboard.press(KEY_LEFT_ALT);
      BootKeyboard.press('a');  // a = q en qwerty
      BootKeyboard.releaseAll();;
      delay(50);
      while(digitalRead(btn6) == LOW) delay(10); // attendre relâchement
      delay(150);
  }

  //////////////// vérification temps /////////////////// 
  if (!lcdOff && (millis() - lastDataTime > SLEEP_TIMEOUT)) {
      lcd.clear();
      lcd.noBacklight();  // éteint le rétro-éclairage
      lcdOff = true;
  }
}