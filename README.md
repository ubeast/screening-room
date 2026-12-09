# Screening Room

*The film collection catalog that feels like going to the movies.*

<p align="center">
  <img src="docs/media/screening-room.webp" width="900"
       alt="A tour of Screening Room: a featured film's disc spinning out of its case, the wall of covers, a film page, its trailer playing in the theater, a round of trivia, adding a DVD by typing its barcode, and the printed catalog">
</p>

<p align="center">
  <b><a href="https://ubeast.github.io/screening-room/">Try it in your browser</a></b>
  &nbsp;·&nbsp; <b><a href="https://github.com/ubeast/screening-room/releases/latest">Download for Mac or Windows</a></b>
  &nbsp;·&nbsp; free &nbsp;·&nbsp; no account &nbsp;·&nbsp; your catalog stays on your computer
</p>

Screening Room turns the DVDs and Blu-rays on your shelf into a beautiful catalog. Type the
number under the barcode on each case, confirm the film, and it fills in the rest: the cover,
the story, the director and cast with their photos, the trailer, and a few surprises. Then
browse your collection the way you'd browse a cinema lobby, and pick tonight's film.

It opens in your web browser, works on Mac and Windows, and starts with a sample shelf of
17 public-domain classics so there's something to look at straight away.

## A look around

| | |
|---|---|
| ![The wall: every cover at a glance, with genre and year filters](docs/media/wall.jpg) | ![The shelf: your films as spines, thicker for longer films](docs/media/shelf.jpg) |
| **The wall.** Every cover at a glance. Filter by genre, year, director or actor. | **The shelf.** Your films as spines on a shelf; long films have thicker spines. |
| ![A film page with the story, cast, trailer button and an admission ticket](docs/media/film-page.jpg) | ![Portraits of the directors in your collection](docs/media/cast.jpg) |
| **The film page.** The story, a famous line, the cast, the trailer, and an admission ticket with your disc's barcode. | **Cast & crew.** A portrait for everyone in your films, and who appears in more than one. |
| ![The links between films through shared actors](docs/media/links.jpg) | ![Printed catalog pages with a cover, cast and a QR code per film](docs/media/print-catalog.jpg) |
| **Links.** How your films connect through shared actors, directors and composers. Pick two and see the chain between them. | **Print.** A catalog booklet of your collection, with a page per film. |

Also inside:
- **Now showing:** a film from your shelf takes the stage, chosen for the moment: holiday films in
  season, a late show after dark, a film's anniversary on the day.
- **The theater:** trailers play in a darkened room, right in the page.
- **Trivia night:** ten questions made from your own films. Faster answers score more.
- **Birthdays and anniversaries:** whose birthday it is this week among the people in your films.
- **Surprise me** picks a film for you, and **Full screen** fills the screen with your collection.

## Adding your discs

![The My Collection panel: paste barcodes, then confirm each film](docs/media/my-collection.jpg)

1. Click **+ My Collection** and type the numbers under the barcodes on your cases.
2. Click **Look up & match**. Screening Room asks: *"Is this Casablanca (1942)?"*
3. Click **Yes, add it to my collection**. If it guessed wrong, choose **No, it's a different film**
   and type the title.

About a minute later the film appears in your catalog with its cover, cast and trailer. When
you're ready, **Hide the 17 sample films** leaves only your own. No scanner or phone needed, and
no AI: the films are looked up in free public sources (a barcode database, Wikipedia and Wikidata).

The free barcode database allows about 100 lookups a day, so a large collection takes a few days by barcode. Adding by title still works after that.

## Getting it

1. **[Download](https://github.com/ubeast/screening-room/releases/latest)** the file for your
   computer: Mac with an Apple chip, Mac with an Intel chip, or Windows.
2. Unzip it and open **Screening Room**. The app isn't signed with a paid Apple or Microsoft
   certificate yet, so the first time your computer warns you. The download page explains the
   one-time click-through.
3. Your catalog opens in your browser. Close the browser tab when you're done; the app closes
   itself.

Your catalog is kept in **Documents/Screening Room**, outside the app, so installing a newer
version never touches it. On Linux, or to run it from the code, see the
[developer guide](DEVELOPMENT.md).

## Your catalog, your computer

- **No account, no ads, no tracking.** Your list of films lives in a folder on your computer.
- **Online only when needed:** looking up a new film, and playing trailers. Browsing works offline.
- **New versions:** once a day the downloaded app asks GitHub whether there's a newer one and, if so,
  shows a download link. Nothing about you or your catalog is sent, and it can be switched off
  ([how](DEVELOPMENT.md#environment-variables)).
- **Optional:** with a free key from TMDB, each film also shows where it can be streamed in your
  country, for when the disc isn't at hand. See the developer guide.

## For developers

How it's built, the data pipeline, the files, building the apps and releases:
[DEVELOPMENT.md](DEVELOPMENT.md).

## Credits and license

Free and open source under the [MIT license](LICENSE). Film information and photos come from
[Wikipedia](https://www.wikipedia.org), [Wikidata](https://www.wikidata.org) and
[Wikimedia Commons](https://commons.wikimedia.org) (each portrait credits its photographer), and
barcodes are looked up with [UPCitemdb](https://www.upcitemdb.com). Streaming information, when
switched on, comes from JustWatch via TMDB; this product uses the TMDB API but is not endorsed or
certified by TMDB. The sample films and their posters are public domain in the United States.

Made by [Michael Schertz](https://github.com/ubeast).
