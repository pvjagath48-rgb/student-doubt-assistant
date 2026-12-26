import re
from difflib import SequenceMatcher

FAQ = {
    "difference between gdp and per capita income":
        "GDP (gross domestic product) is the total market value of all final goods "
        "and services produced within a country during a period. Per capita income "
        "is the average income per person, usually calculated by dividing a country's "
        "national income by its population. GDP measures the size of an economy, "
        "while per capita income gives a rough indication of the average standard of "
        "living. A country can have a high GDP but a lower per capita income if its "
        "population is large.",
    "what is the difference between gdp and per capita income":
        "GDP (gross domestic product) is the total market value of all final goods "
        "and services produced within a country during a period. Per capita income "
        "is the average income per person, usually calculated by dividing a country's "
        "national income by its population. GDP measures the size of an economy, "
        "while per capita income gives a rough indication of the average standard of "
        "living. A country can have a high GDP but a lower per capita income if its "
        "population is large.",
    "what is an ai":
        "Artificial intelligence (AI) is the ability of a computer system to perform "
        "tasks that usually require human intelligence, such as understanding language, "
        "recognising patterns, learning from data and making decisions.",
    "what is an ai model":
        "An AI model is a program trained on large amounts of data to recognise "
        "patterns and make predictions or generate content. Examples include "
        "image classifiers, chatbots and recommendation systems.",
    "what is the difference between a compiler and an interpreter":
        "A compiler translates the whole program into machine code before it runs, "
        "so execution is fast. An interpreter translates and runs the program line "
        "by line, so it is slower but easier to debug.",
    "what is a rest api":
        "A REST API lets programs communicate over HTTP using standard methods "
        "such as GET, POST, PUT and DELETE. Each URL represents a resource, and "
        "data is usually exchanged as JSON.",
    "what is the difference between an abstract class and an interface in java":
        "An abstract class can have fields, constructors and both abstract and "
        "concrete methods, and a class can extend only one. An interface defines "
        "a contract of methods, and a class can implement many interfaces.",
    "explain polymorphism with a simple java example":
        "Polymorphism means one interface, many forms. Example: Animal a = new Dog(); "
        "a.sound(); calls Dog's sound() at run time even though the variable type "
        "is Animal. This is method overriding.",
    "what is the difference between == and equals in java":
        "== compares references (whether two variables point to the same object). "
        "equals() compares the contents of the objects, for example two Strings "
        "with the same characters.",
    "what is the difference between a microcontroller and a microprocessor":
        "A microprocessor is only the CPU and needs external memory and I/O chips. "
        "A microcontroller has the CPU, memory and I/O peripherals on one chip, "
        "which makes it suitable for embedded systems.",
    "what is pwm and where is it used":
        "PWM (Pulse Width Modulation) switches a digital signal on and off quickly "
        "and varies the on-time (duty cycle) to control average power. It is used "
        "for motor speed control, LED dimming and servo positioning.",
}


def _clean(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9= ]", "", text.lower())).strip()


def find_answer(question):
    q = _clean(question)
    exact = FAQ.get(q)
    if exact:
        return exact

    # The offline answers should still help when a student makes a small typo.
    # This is especially useful when the remote model is unavailable.
    best_key = None
    best_ratio = 0.0
    for key in FAQ:
        ratio = SequenceMatcher(None, q, key).ratio()
        if ratio > best_ratio:
            best_key, best_ratio = key, ratio
    if best_key and best_ratio >= 0.86:
        return FAQ[best_key]
    return None
