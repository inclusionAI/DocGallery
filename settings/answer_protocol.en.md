# Unified JSON answer protocol (English translation)

This is an English translation of `answer_protocol.zh.md`. The Chinese text was included verbatim in the user message of every question; this translation was not shown to the models. "DocGallery120" in the title of the Chinese text is the working name of the benchmark at the time of the runs.

Protocol identifier: `dg-json-1.0`. The input of every question must actually contain this protocol; giving the model only the file name of the protocol or a link to it is not allowed.

## 1. Final answer and common envelope

The final answer must be one complete, single-line, UTF-8 JSON **object** whose outermost level is `{}`; it must not be an array, a number, a string or `null`. Even if the question has only one result, the result goes into the field the question defines; list results go into the array field the question defines.

The final answer must not contain Markdown code fences, reasoning, explanations, prefixes, suffixes, a second answer, comments or extra fields. A hidden reasoning channel provided separately by the model API is not part of the final answer, and the test program must not append it to the final answer.

Only ASCII spaces, tabs, carriage returns and line feeds at the beginning and end of the answer are ignored. After this transport whitespace is ignored, the text must follow the single serialization below:

* No spaces or line breaks at JSON syntax positions; spaces that belong to the **content** of a string are not removed for this reason.
* Object keys at every level are sorted in ascending order of the Unicode code points of the key names.
* Object keys and strings use ASCII double quotes. Single quotes, full-width quotes, trailing commas, duplicate keys, `NaN`, `Infinity` and `undefined` are forbidden.
* Strings are written in Unicode NFC. Characters that can be written directly, such as Chinese characters and Latin letters, are written directly and not replaced by `\uXXXX`; standard escapes are used only for the double quote, the backslash and control characters, which JSON requires to be escaped. `/` is not escaped.
* Every field declared in the question must be output, and no key may be added or removed. Key names must match the schema of the question exactly in case, Chinese characters, underscores and digits.

Each final answer is at most 262,144 bytes in UTF-8, and a single number literal is at most 1,024 characters. These limits also apply to non-compliant output; truncated content is not scored.

## 2. Integers, decimals and computation

**Integers** use ASCII digits and, where needed, an ASCII minus sign; no plus sign, leading zeros, decimal point, exponent, thousands separator, unit or percent sign. Zero is written `0`, not `-0`.

**Decimals** use plain decimal notation: no scientific notation, no plus sign, no thousands separator, and digits on both sides of the decimal point. A positive number below one is written `0.25`, not `.25`.

When the question or a field description says "keep n decimal places" or "n decimal places", the default meaning is: compute exactly in decimal arithmetic, without rounding intermediate steps unless the question states otherwise; round the final value with `ROUND_HALF_UP` and keep exactly n decimal places, including any necessary trailing zeros. Midpoints are rounded away from zero, e.g. the demonstration values `1.235` → `1.24` and `-1.235` → `-1.24`. If the rounded result is zero, no minus sign is kept.

When a field explicitly requires rounding down or up, use the mathematical floor or ceiling respectively; truncating digits is not the same as rounding a negative number down. When the question explicitly prescribes rounding at an intermediate step, follow it.

When no fixed number of decimal places is given and the field is declared "exact decimal" or `shortest_decimal`, use the shortest plain decimal: drop trailing zeros of the fractional part, and if the value becomes an integer, drop the decimal point. Do not add an error tolerance of your own in order to match the scorer. When the question requires a computation according to significant-figure rules shown in the image, apply those rules first to obtain the reported value, then serialize it as the field declares; `shortest_decimal` does not mean that numerical rounding is skipped.

JSON numbers are not quoted. A numeric string is not the same type as a number; a boolean is not a number either.

The **unit and dimension** of percentages, ratios, angles, lengths, temperatures, currencies, rates and similar quantities **follow the field description of the question**. For example, when a value is to be "expressed as a percentage", the field holds the percentage itself, not divided by 100 and without `%`. Units are usually stated in the field description and are not repeated in the answer. Independent pieces of information, such as an amount and a currency code, a value and a unit, or a number and a name, must not be combined into one string.

## 3. Chinese, English and identifiers

Text is copied from the chart, column or label the question specifies. Simplified and traditional Chinese, English letter case, spaces, hyphens, apostrophes, punctuation and leading zeros are all significant: no automatic translation, no synonym rewriting, no added brand names, no abbreviation of full names, and no switching between full-width and half-width forms. Each question must say whether the full name, a short name, a code or a title is required; when the image contains several forms, a question may not simply say "copy as in the image" and leave the model to guess which one.

An identifier that consists only of digits is still declared a JSON string if its leading zeros are meaningful or it does not take part in arithmetic. Independent pieces of information such as numbers, names, floors, directions and values go into separate fields. Spaces inside an English proper name do not mean that it must be split into words; a "full institution name" can be one name field.

Line breaks caused by typesetting are not written as line breaks in the answer: consecutive Chinese characters are joined, and English words are separated by one ASCII space; visible hyphens, brackets and other punctuation are kept. The JSON escape `\n` is used only when a field explicitly requires copying the original line breaks character by character. If a field description explicitly excludes parenthetical notes, units or availability status, they are not added to the name.

## 4. Booleans, enumerations, missing values and empty sets

Booleans are written only as the JSON values `true` and `false`, not as `True`, `False`, `0`, `1`, `是` (yes), `否` (no) or quoted boolean words.

Finite states use a complete enumeration or a boolean field published in the question; a question may not publish only the correct option. When no member meets the condition, the array is written `[]`; having no member is not `null`. `null` may be written only when the field description explicitly allows it and the corresponding condition holds. `null`, the empty string, zero, `[]` and "none" are not interchangeable. Being unable to solve the question is not the same as the "no result" defined by the question.

## 5. Dates, times, durations and fractions

The fields of each question distinguish the following meanings; the model is not left to guess:

* Full Gregorian date: `YYYY-MM-DD`; year and month: `YYYY-MM`; month and day only: `MM-DD`. A year must not be invented from missing information.
* Clock time: 24-hour `HH:MM` or `HH:MM:SS`, with the precision stated by the field; two digits per part, ASCII colons, no date or time zone added.
* When a time is to be rounded to the whole minute, compute on a continuous time axis, with 30 seconds rounding up to the next minute; carry over across hours and days. Truncate only when the question requires the seconds to be dropped; truncation is not rounding.
* When a date and a time are asked separately, they go into separate date and time fields. A day offset is output only when the question requires it; 25:00 is not taken to mean 01:00 of the same day.
* A duration is not a clock time. A numeric field in the unit declared by the question is preferred; if minutes and seconds are to be given separately, they are separate integers, and a duration is not entered as a time of day.
* Lunar calendar dates, historical eras and reign titles follow the field description of the question; they are not converted to the Gregorian calendar on one's own, and results in several calendars are not combined.
* A rational number in lowest terms is an object with two integers, `numerator` and `denominator`; the denominator is positive, the two are coprime, and zero is 0/1. A compound string with a slash is not allowed.

## 6. Arrays and nested objects

The element type of an array, the meaning of its members, whether repetition is meaningful, and the order are stated in the field description of the question. Sequences in time, paths, table row order and item-by-item correspondence with input entities keep the order the question defines; the correspondence must not be broken to obtain a sorted order.

An array that represents a set must not contain duplicate members. By default numbers are sorted in ascending numerical order, strings in ascending order of Unicode code points, and objects in ascending order of the Unicode code points of their canonical JSON text. If a question uses another sort key or a natural order, it must say so explicitly, and that takes precedence over this default. An empty set is written `[]`.

Nested objects follow the same rules on fields, types and key order. Several entities are written as an array of objects, with the entity identifier and the value in separate fields; "which entity" must not be hidden in a required key name that only the correct entity carries. The schema of a question must not reveal, through the number of members in the current reference answer, how many items are to be selected.

The "format example" at the end of each question uses placeholder or fictitious values and only shows the complete fields, nesting, types and serialization of the question; it is not the answer. The length of a variable-length array in the example does not fix the number of members of the answer; fixed-length arrays still follow the question. Enumeration values in the example only show a legal spelling and do not indicate which option to choose.

## 7. Demonstration (unrelated to the actual questions)

The fields and values below are fictitious and serve only to demonstrate the protocol; they correspond to no actual question or image. Suppose the demonstration fields express, in order, an identifier, whether it is enabled, a Chinese label, a mass in kilograms (two decimal places) and a note that may be null. A canonical answer could then be:

`{"demo_code":"DEMO-X9","demo_enabled":true,"demo_label":"演示构件甲","demo_mass_kg":12.30,"demo_note":null}`

A question may use different field names, types and nesting; the demonstration fields must not be copied as an answer.

## 8. Scoring and diagnostics

Each question accepts only the unique canonical JSON answer determined by the common protocol and the field rules of the question. When all required content and format conditions are met, the strict reward is 1, otherwise 0. Content diagnostics, format diagnostics and the strict reward are stored separately, and a violation of the answer envelope is not reported as a calculation error.

Parsing does not pick the reference answer out of several candidate answers, and there is no extraction guided by the reference answer and no semantic fallback with a model. Technical interruptions and corrupted samples are marked and excluded by the caller independently; a sample may not be excluded automatically because the model answered incorrectly, gave an empty answer, or stated that it could not see the image clearly.
