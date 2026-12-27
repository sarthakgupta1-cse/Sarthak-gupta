#!/bin/sh
# Usage: render.sh <font-dir>   Writes the SVG, the 48x36 in vector PDF and a 150 dpi JPG next to this script.
set -e
cd "$(dirname "$0")"
python3 build.py "$1" sarthak-2027-planner-48x36in.svg
node -e '
const {chromium}=require("playwright"),fs=require("fs");(async()=>{
const b=await chromium.launch(),p=await b.newPage();
await p.setContent("<style>@page{size:48in 36in;margin:0}body{margin:0}svg{display:block}</style>"+fs.readFileSync("sarthak-2027-planner-48x36in.svg","utf8"));
await p.pdf({path:"sarthak-2027-planner-48x36in.pdf",width:"48in",height:"36in",printBackground:true,pageRanges:"1"});
await b.close()})()'
pdftoppm -r 150 -jpeg -jpegopt quality=95 -singlefile sarthak-2027-planner-48x36in.pdf sarthak-2027-planner-48x36in-150dpi
