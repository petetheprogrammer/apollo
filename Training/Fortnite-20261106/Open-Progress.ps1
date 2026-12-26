$studio = 'C:\Users\proxs\AppData\Local\ApolloDatasetStudio\versions\20261018-studio-live-progress\ApolloDatasetStudio.exe'
$run = 'C:\Users\proxs\Documents\ApolloModels\Fortnite\fortnite-yolo11s-curated-v1-20261106'
Start-Process -FilePath $studio -ArgumentList @('--watch-training', ('"' + $run + '"'))
